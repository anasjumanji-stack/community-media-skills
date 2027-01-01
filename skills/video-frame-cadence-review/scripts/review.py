#!/usr/bin/env python3
"""Read-only offline actual video PTS cadence analysis of one local MP4."""
import argparse
from fractions import Fraction
import json
import math
import os
from pathlib import Path
import re
import selectors
import shutil
import stat
import statistics
import subprocess
import sys
import time

MAX_FILE = 512 * 1024 * 1024
MAX_DURATION = 600
MAX_SIDE = 4096
MAX_PIXELS = 8_500_000
MAX_FRAMES = 36_000
MAX_PROBE_BYTES = 65_536
MAX_FRAME_BYTES = 8 * 1024 * 1024
MAX_ISSUES = 200
MAX_PTS = 10**18
PROBE_TIMEOUT = 15
FRAMES_TIMEOUT = 90


class ReviewError(Exception):
    def __init__(self, reason, unavailable=False):
        super().__init__(reason)
        self.reason = reason
        self.unavailable = unavailable


def rational(value, path, low, high):
    if type(value) is not str or len(value) > 24 or not re.fullmatch(
        r"[0-9]{1,9}(?:\.[0-9]{1,9}|/[0-9]{1,9})?", value
    ):
        raise ReviewError(path)
    try:
        x = Fraction(value)
    except (ValueError, ZeroDivisionError):
        raise ReviewError(path)
    if not low <= x <= high:
        raise ReviewError(path)
    return x


def thresholds(fps, tolerance):
    return (rational(fps, "invalid_expected_fps", Fraction(1, 10), Fraction(240)),
            rational(tolerance, "invalid_tolerance_ms", Fraction(0), Fraction(1000)))


def open_root(root):
    if os.name != "posix" or not hasattr(os, "O_NOFOLLOW") or not hasattr(os, "O_DIRECTORY"):
        raise ReviewError("safe_local_descriptor_unavailable", True)
    p = Path(root)
    if ".." in p.parts:
        raise ReviewError("invalid_root")
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    try:
        fd = os.open("/" if p.is_absolute() else ".", flags)
    except (OSError, ValueError):
        raise ReviewError("invalid_or_symlink_root")
    try:
        for part in p.parts[1:] if p.is_absolute() else p.parts:
            if part in ("", "."):
                continue
            new = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = new
        return fd
    except (OSError, ValueError):
        os.close(fd)
        raise ReviewError("invalid_or_symlink_root")


def open_video(root, relative):
    relative = os.fspath(relative)
    p = Path(relative)
    if p.is_absolute() or not p.parts or any(part in ("", ".", "..") or part.startswith(".") for part in p.parts) or p.suffix.lower() != ".mp4" or "\\" in relative or ":" in relative:
        raise ReviewError("invalid_relative_mp4_path")
    directory = open_root(root)
    fd = None
    try:
        for part in p.parts[:-1]:
            new = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=directory)
            os.close(directory)
            directory = new
        fd = os.open(p.parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or not 1 <= info.st_size <= MAX_FILE:
            raise ReviewError("not_regular_or_size_out_of_bounds")
        for container in ("/proc/self/fd", "/dev/fd"):
            path = f"{container}/{fd}"
            if os.path.exists(path):
                return fd, path, info
        raise ReviewError("safe_local_descriptor_unavailable", True)
    except (OSError, ValueError):
        if fd is not None:
            os.close(fd)
        raise ReviewError("invalid_or_symlink_video_path")
    except ReviewError:
        if fd is not None:
            os.close(fd)
        raise
    finally:
        os.close(directory)


def bounded_local(args, fd, limit, timeout):
    """Read pipe incrementally; enforce real byte and deadline bounds before parsing."""
    proc = None
    sel = selectors.DefaultSelector()
    data = bytearray()
    deadline = time.monotonic() + timeout
    try:
        os.lseek(fd, 0, os.SEEK_SET)
        proc = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, pass_fds=(fd,))
        sel.register(proc.stdout, selectors.EVENT_READ, "stdout")
        sel.register(proc.stderr, selectors.EVENT_READ, "stderr")
        while sel.get_map():
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise ReviewError("ffprobe_timeout")
            events = sel.select(remaining)
            if not events:
                raise ReviewError("ffprobe_timeout")
            for key, _ in events:
                if key.data == "stderr":
                    error = os.read(key.fileobj.fileno(), 4096)
                    if error:
                        raise ReviewError("ffprobe_reported_error")
                    sel.unregister(key.fileobj)
                    continue
                chunk = os.read(key.fileobj.fileno(), min(65_536, limit - len(data) + 1))
                if not chunk:
                    sel.unregister(key.fileobj)
                    continue
                data.extend(chunk)
                if len(data) > limit:
                    raise ReviewError("ffprobe_output_limit_exceeded")
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise ReviewError("ffprobe_timeout")
        try:
            code = proc.wait(timeout=remaining)
        except subprocess.TimeoutExpired:
            raise ReviewError("ffprobe_timeout")
        if code != 0:
            raise ReviewError("ffprobe_failed_or_incomplete")
        return bytes(data)
    except OSError:
        raise ReviewError("ffprobe_unavailable", True)
    finally:
        sel.close()
        if proc is not None:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
            if proc.stdout is not None:
                proc.stdout.close()
            if proc.stderr is not None:
                proc.stderr.close()


def ffprobe_base(ffprobe):
    return [ffprobe, "-v", "error", "-max_alloc", "67108864",
            "-protocol_whitelist", "file,pipe", "-f", "mov",
            "-enable_drefs", "0", "-use_absolute_path", "0", "-threads", "2"]


def parse_metadata(raw):
    try:
        obj = json.loads(raw)
        if "mp4" not in obj["format"]["format_name"].split(","):
            raise ValueError()
        streams = [s for s in obj["streams"]
                   if s.get("codec_type") == "video" and not s.get("disposition", {}).get("attached_pic", 0)]
        if len(streams) != 1:
            raise ReviewError("ambiguous_or_missing_video_stream")
        s = streams[0]
        w, h, index = int(s["width"]), int(s["height"]), int(s["index"])
        duration = float(s["duration"])
        time_base = Fraction(s["time_base"])
        if not 0 < time_base <= 1 or time_base.numerator > 10**9 or time_base.denominator > 10**9:
            raise ReviewError("invalid_stream_time_base")
        declared = s.get("nb_frames")
        if declared in (None, "N/A"):
            declared = None
        else:
            declared = int(declared)
            if declared < 0:
                raise ValueError()
    except (KeyError, TypeError, ValueError, ZeroDivisionError, json.JSONDecodeError):
        raise ReviewError("mp4_probe_failed")
    if (not 1 <= w <= MAX_SIDE or not 1 <= h <= MAX_SIDE or w * h > MAX_PIXELS
            or not math.isfinite(duration) or not 0 < duration <= MAX_DURATION or index < 0):
        raise ReviewError("media_bounds_exceeded")
    if declared is not None and declared > MAX_FRAMES:
        raise ReviewError("declared_frame_count_exceeds_limit")

    def metadata_rate(v):
        if isinstance(v, str) and len(v) <= 24 and re.fullmatch(r"[0-9]{1,10}/[0-9]{1,10}", v):
            return v
        return None
    return {"width": w, "height": h, "stream_index": index, "duration_seconds": duration,
            "time_base": str(time_base), "declared_frame_count": declared,
            "metadata_r_frame_rate": metadata_rate(s.get("r_frame_rate")),
            "metadata_avg_frame_rate": metadata_rate(s.get("avg_frame_rate"))}


def probe(ffprobe, fd, path):
    args = ffprobe_base(ffprobe) + [
        "-show_entries",
        "stream=index,codec_type,width,height,duration,time_base,r_frame_rate,avg_frame_rate,nb_frames:stream_disposition=attached_pic:format=format_name",
        "-of", "json", "-i", path]
    return parse_metadata(bounded_local(args, fd, MAX_PROBE_BYTES, PROBE_TIMEOUT))


def parse_frames(raw):
    try:
        frames = json.loads(raw)["frames"]
    except (KeyError, TypeError, ValueError, json.JSONDecodeError):
        raise ReviewError("invalid_frame_timestamp_output")
    if type(frames) is not list or not frames or len(frames) > MAX_FRAMES:
        raise ReviewError("empty_or_excessive_frame_timestamp_count")
    pts = []
    for f in frames:
        if type(f) is not dict:
            raise ReviewError("invalid_frame_timestamp_output")
        value = f.get("pts")
        if value is None or value == "N/A":
            pts.append(None)
            continue
        if type(value) is str and re.fullmatch(r"-?[0-9]{1,19}", value):
            value = int(value)
        if type(value) is not int or abs(value) > MAX_PTS:
            raise ReviewError("invalid_frame_timestamp_value")
        pts.append(value)
    return pts


def extract_pts(ffprobe, fd, path, stream_index):
    args = ffprobe_base(ffprobe) + [
        "-select_streams", str(stream_index), "-show_frames",
        "-show_entries", "frame=pts", "-of", "json", "-i", path]
    return parse_frames(bounded_local(args, fd, MAX_FRAME_BYTES, FRAMES_TIMEOUT))


def shown(x):
    return round(float(x), 9)


def analyze(pts, meta, fps, tolerance):
    if not pts:
        raise ReviewError("empty_or_excessive_frame_timestamp_count")
    time_base = Fraction(meta["time_base"])
    target = Fraction(1000) / fps
    issue_counts = {"missing_pts": 0, "duplicate_pts": 0, "nonmonotonic_adjacent_pts": 0,
                    "irregular_positive_interval": 0, "short_interval": 0, "long_interval": 0}
    issue_list = []
    total_issues = 0
    seen_pts = set()
    positive = []
    previous = None
    previous_index = None

    def record(kind, index, **extra):
        nonlocal total_issues
        issue_counts[kind] += 1
        total_issues += 1
        if len(issue_list) < MAX_ISSUES:
            issue_list.append({"type": kind, "frame_index": index, **extra})

    for i, value in enumerate(pts):
        if value is None:
            record("missing_pts", i)
            previous = None
            previous_index = None
            continue
        if value in seen_pts:
            record("duplicate_pts", i, pts=value)
        seen_pts.add(value)
        if previous is not None:
            delta = Fraction(value - previous) * time_base * 1000
            if delta < 0:
                record("nonmonotonic_adjacent_pts", i, previous_frame_index=previous_index,
                       delta_ms=shown(delta))
            elif delta > 0:
                positive.append(delta)
                if abs(delta - target) > tolerance:
                    direction = "short_interval" if delta < target else "long_interval"
                    issue_counts[direction] += 1
                    record("irregular_positive_interval", i, previous_frame_index=previous_index,
                           delta_ms=shown(delta), direction=direction)
        previous = value
        previous_index = i
    complete_monotonic = (len(pts) >= 2 and not issue_counts["missing_pts"]
                          and not issue_counts["duplicate_pts"] and not issue_counts["nonmonotonic_adjacent_pts"])
    span = Fraction(pts[-1] - pts[0]) * time_base if complete_monotonic else None
    observed_rate = Fraction(len(pts) - 1) / span if span is not None and span > 0 else None
    median = statistics.median(positive) if positive else None
    flags = []
    if total_issues:
        flags.append("timestamp_issues")
    if len(pts) < 2 or not positive:
        flags.append("insufficient_positive_intervals")
    declared = meta["declared_frame_count"]
    if declared is not None and declared != len(pts):
        flags.append("declared_frame_count_differs")
    sampled_indices = sorted(set(range(min(8, len(pts)))) |
                             set(range(max(0, len(pts) - 8), len(pts))))
    samples = []
    for i in sampled_indices:
        tick = pts[i]
        previous_tick = pts[i - 1] if i > 0 else None
        samples.append({"frame_index": i, "pts": tick,
                        "presentation_time_seconds": shown(Fraction(tick) * time_base) if tick is not None else None,
                        "delta_from_previous_ms": shown(Fraction(tick - previous_tick) * time_base * 1000)
                        if tick is not None and previous_tick is not None else None})
    return (1 if flags else 0), {
        "status": "review" if flags else "complete",
        "reason": "timestamp_review_required" if flags else "declared_cadence_criteria_met",
        "media": meta,
        "expected": {"fps": str(fps), "interval_ms": shown(target), "tolerance_ms": shown(tolerance)},
        "decoded_frame_entries": len(pts),
        "pts_present": len(pts) - issue_counts["missing_pts"],
        "first_last_pts_samples": samples,
        "positive_adjacent_interval_count": len(positive),
        "observed_presentation_fps": shown(observed_rate) if observed_rate is not None else None,
        "strictly_increasing_pts_span_seconds": shown(span) if span is not None else None,
        "positive_interval_ms": {
            "minimum": shown(min(positive)) if positive else None,
            "median": shown(median) if median is not None else None,
            "maximum": shown(max(positive)) if positive else None,
            "mean": shown(sum(positive) / len(positive)) if positive else None,
        },
        "median_positive_interval_fps": shown(Fraction(1000) / median) if median is not None else None,
        "issue_counts": issue_counts, "issues": issue_list,
        "omitted_issue_entries": total_issues - len(issue_list), "flags": flags
    }


def review(root, video, expected_fps, tolerance_ms):
    fd = None
    try:
        fps, tolerance = thresholds(expected_fps, tolerance_ms)
        ffprobe = shutil.which("ffprobe")
        if not ffprobe:
            raise ReviewError("ffprobe_unavailable", True)
        fd, path, before = open_video(root, video)
        meta = probe(ffprobe, fd, path)
        pts = extract_pts(ffprobe, fd, path, meta["stream_index"])
        after = os.fstat(fd)
        if (before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (after.st_size, after.st_mtime_ns, after.st_ctime_ns):
            raise ReviewError("video_changed_during_review")
        return analyze(pts, meta, fps, tolerance)
    except ReviewError as exc:
        return 2, {"status": "unavailable" if exc.unavailable else "invalid", "reason": exc.reason}
    except (OSError, ValueError, OverflowError, RecursionError):
        return 2, {"status": "invalid", "reason": "local_timestamp_analysis_failed"}
    finally:
        if fd is not None:
            os.close(fd)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", required=True)
    p.add_argument("--video", required=True)
    p.add_argument("--expected-fps", required=True, help="exact rational e.g. 24 or 30000/1001")
    p.add_argument("--tolerance-ms", required=True, help="explicit interval tolerance in ms")
    a = p.parse_args(argv)
    code, report = review(a.root, a.video, a.expected_fps, a.tolerance_ms)
    print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False))
    return code


if __name__ == "__main__":
    sys.exit(main())
