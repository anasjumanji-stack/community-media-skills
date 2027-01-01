#!/usr/bin/env python3
"""Read-only offline audio/video presentation interval alignment review of one local MP4."""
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
import subprocess
import sys
import time

MAX_FILE = 512 * 1024 * 1024
MAX_DURATION = 600
MAX_SIDE = 4096
MAX_PIXELS = 8_500_000
MAX_FRAMES = 36_000
MAX_AUDIO_FRAMES = 40_000
MAX_AUDIO_SAMPLES = 96_000_000
MAX_PROBE_BYTES = 65_536
MAX_FRAME_BYTES = 12 * 1024 * 1024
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


def alignment_thresholds(overlap, start, end, discontinuity):
    return (rational(overlap, "invalid_min_overlap_percent", Fraction(0), Fraction(100)),
            rational(start, "invalid_max_start_delta_ms", Fraction(0), Fraction(10_000)),
            rational(end, "invalid_max_end_delta_ms", Fraction(0), Fraction(10_000)),
            rational(discontinuity, "invalid_max_discontinuity_ms", Fraction(0), Fraction(1000)))


def parse_streams(raw):
    try:
        obj = json.loads(raw)
        if "mp4" not in obj["format"]["format_name"].split(","):
            raise ValueError()
        container_duration = float(obj["format"]["duration"])
        video = [s for s in obj["streams"] if s.get("codec_type") == "video"
                 and not s.get("disposition", {}).get("attached_pic", 0)]
        audio = [s for s in obj["streams"] if s.get("codec_type") == "audio"]
        if len(video) != 1 or len(audio) != 1:
            raise ReviewError("ambiguous_or_missing_audio_video_stream")
        v, a = video[0], audio[0]
        w, h = int(v["width"]), int(v["height"])
        rate, channels = int(a["sample_rate"]), int(a["channels"])
        vi, ai = int(v["index"]), int(a["index"])
        if (not math.isfinite(container_duration) or not 0 < container_duration <= MAX_DURATION
                or not 1 <= w <= MAX_SIDE or not 1 <= h <= MAX_SIDE or w*h > MAX_PIXELS
                or not 8000 <= rate <= 192000 or not 1 <= channels <= 8 or vi < 0 or ai < 0
                or vi == ai or container_duration * rate * channels > MAX_AUDIO_SAMPLES):
            raise ReviewError("media_bounds_exceeded")
    except (KeyError, TypeError, ValueError, OverflowError, json.JSONDecodeError):
        raise ReviewError("mp4_probe_failed")
    return {"container_duration_seconds": container_duration, "video": v, "audio": a}


def probe(ffprobe, fd, path):
    args = ffprobe_base(ffprobe) + [
        "-show_entries",
        "stream=index,codec_type,width,height,start_pts,start_time,duration_ts,duration,time_base,sample_rate,channels,nb_frames:stream_disposition=attached_pic:format=format_name,duration",
        "-of", "json", "-i", path]
    return parse_streams(bounded_local(args, fd, MAX_PROBE_BYTES, PROBE_TIMEOUT))


def integer_field(value):
    if type(value) is str and re.fullmatch(r"-?[0-9]{1,19}", value):
        value = int(value)
    return value if type(value) is int and abs(value) <= MAX_PTS else None


def fraction_field(value):
    if not isinstance(value, (str, int)) or isinstance(value, bool) or len(str(value)) > 32:
        return None
    if not re.fullmatch(r"[+-]?[0-9]{1,19}(?:\.[0-9]{1,9}|/[0-9]{1,9})?", str(value)):
        return None
    try:
        f = Fraction(value)
    except (ZeroDivisionError, ValueError):
        return None
    return f if abs(f) <= MAX_PTS and f.denominator <= 10**9 else None


def shown(value):
    return round(float(value), 9) if value is not None else None


def header(s):
    flags = []
    tb = fraction_field(s.get("time_base"))
    if tb is None or not 0 < tb <= 1:
        flags.append("header_time_base_missing_or_invalid")
        tb = None
    sp = integer_field(s.get("start_pts"))
    dt = integer_field(s.get("duration_ts"))
    st = fraction_field(s.get("start_time"))
    dur = fraction_field(s.get("duration"))
    if sp is None:
        flags.append("header_start_pts_missing_or_invalid")
    if dt is None or dt <= 0:
        flags.append("header_duration_ts_missing_or_invalid")
        dt = None
    if st is None:
        flags.append("header_start_time_missing_or_invalid")
    if dur is None or not 0 < dur <= MAX_DURATION:
        flags.append("header_duration_missing_or_invalid")
        dur = None
    start = sp * tb if sp is not None and tb is not None else None
    length = dt * tb if dt is not None and tb is not None else None
    if length is not None and length > MAX_DURATION:
        flags.append("header_pts_duration_out_of_bounds")
        length = None
    # FFprobe's decimal seconds are normally rounded; allow one stream tick plus 1us.
    if start is not None and st is not None and abs(start - st) > tb + Fraction(1, 1_000_000):
        flags.append("header_start_pts_decimal_conflict")
    if length is not None and dur is not None and abs(length - dur) > tb + Fraction(1, 1_000_000):
        flags.append("header_duration_pts_decimal_conflict")
    end = start + length if start is not None and length is not None else None
    return tb, start, end, {
        "stream_index": int(s["index"]), "time_base": str(tb) if tb is not None else None,
        "declared_start_pts": sp, "declared_duration_ts": dt,
        "declared_start_time_seconds": shown(st), "declared_duration_seconds": shown(dur),
        "pts_derived_start_seconds": shown(start), "pts_derived_end_seconds": shown(end),
        "flags": flags
    }


def parse_frames(raw, max_frames):
    try:
        frames = json.loads(raw)["frames"]
    except (KeyError, TypeError, ValueError, json.JSONDecodeError):
        raise ReviewError("invalid_frame_interval_output")
    if type(frames) is not list or not frames or len(frames) > max_frames or any(type(f) is not dict for f in frames):
        raise ReviewError("empty_or_excessive_frame_interval_count")
    return frames


def extract_frames(ffprobe, fd, path, stream_index, max_frames):
    args = ffprobe_base(ffprobe) + [
        "-select_streams", str(stream_index), "-show_frames",
        "-show_entries", "frame=stream_index,media_type,pts,duration,pkt_duration,nb_samples,sample_rate",
        "-of", "json", "-i", path]
    return parse_frames(bounded_local(args, fd, MAX_FRAME_BYTES, FRAMES_TIMEOUT), max_frames)


def merge(intervals):
    """Union measured intervals for coverage; order checks are performed separately."""
    out = []
    for start, end in sorted(intervals):
        if out and start <= out[-1][1]:
            out[-1] = (out[-1][0], max(out[-1][1], end))
        else:
            out.append((start, end))
    return out


def union_length(intervals):
    return sum((end - start for start, end in intervals), Fraction(0))


def intersection_length(a, b):
    total = Fraction(0)
    i = j = 0
    while i < len(a) and j < len(b):
        lo, hi = max(a[i][0], b[j][0]), min(a[i][1], b[j][1])
        if hi > lo:
            total += hi - lo
        if a[i][1] <= b[j][1]:
            i += 1
        else:
            j += 1
    return total


def intervals(frames, s, tb, kind, discontinuity):
    issues = []
    counts = {}
    all_issues = 0
    intervals_out = []
    previous_start = previous_end = None
    previous_index = None
    invalid = False
    audio_rate = int(s["sample_rate"]) if kind == "audio" else None

    def issue(name, index, **values):
        nonlocal all_issues
        all_issues += 1
        counts[name] = counts.get(name, 0) + 1
        if len(issues) < MAX_ISSUES:
            issues.append({"type": name, "frame_index": index, **values})

    for index, frame in enumerate(frames):
        if frame.get("stream_index") != int(s["index"]) or frame.get("media_type") != kind:
            issue("unexpected_frame_stream_or_type", index)
            invalid = True
            previous_start = previous_end = previous_index = None
            continue
        pts = integer_field(frame.get("pts"))
        if pts is None:
            issue("missing_or_invalid_frame_pts", index)
            invalid = True
            previous_start = previous_end = previous_index = None
            continue
        start = pts * tb
        ticks = integer_field(frame.get("duration"))
        other_ticks = integer_field(frame.get("pkt_duration"))
        if ticks is not None and ticks <= 0:
            ticks = None
        if other_ticks is not None and other_ticks <= 0:
            other_ticks = None
        if ticks is not None and other_ticks is not None and ticks != other_ticks:
            issue("frame_and_packet_duration_conflict", index)
        if ticks is None:
            ticks = other_ticks
        if kind == "audio":
            count = integer_field(frame.get("nb_samples"))
            frame_rate = frame.get("sample_rate")
            if frame_rate is not None and integer_field(frame_rate) != audio_rate:
                issue("audio_frame_sample_rate_conflicts", index)
                invalid = True
                previous_start = previous_end = previous_index = None
                continue
            if count is None or count <= 0 or count > audio_rate * MAX_DURATION:
                issue("missing_or_invalid_audio_sample_count", index)
                invalid = True
                previous_start = previous_end = previous_index = None
                continue
            duration = Fraction(count, audio_rate)
            # AAC/other codecs may report a packet duration trimmed by an edit
            # list while decoded samples retain padding. Record, do not infer cause.
            if ticks is not None and abs(duration - ticks * tb) * 1000 > discontinuity:
                issue("decoded_samples_vs_reported_duration_disagree", index,
                      difference_ms=shown((duration - ticks * tb) * 1000))
        else:
            if ticks is None:
                issue("missing_or_invalid_video_frame_duration", index)
                invalid = True
                previous_start = previous_end = previous_index = None
                continue
            duration = ticks * tb
        if not 0 < duration <= MAX_DURATION:
            issue("frame_duration_out_of_bounds", index)
            invalid = True
            previous_start = previous_end = previous_index = None
            continue
        end = start + duration
        if previous_start is not None:
            if start == previous_start:
                issue("duplicate_adjacent_pts", index, previous_frame_index=previous_index)
            elif start < previous_start:
                issue("nonmonotonic_adjacent_pts", index, previous_frame_index=previous_index)
            difference = (start - previous_end) * 1000
            if abs(difference) > discontinuity:
                issue("presentation_gap" if difference > 0 else "presentation_overlap", index,
                      previous_frame_index=previous_index, delta_ms=shown(difference))
        intervals_out.append((start, end))
        previous_start, previous_end, previous_index = start, end, index
    merged = merge(intervals_out) if intervals_out and not invalid else []
    if merged:
        start, end = merged[0][0], merged[-1][1]
        covered = union_length(merged)
    else:
        start = end = covered = None
    return (start, end, merged), {
        "decoded_frame_entries": len(frames), "valid_interval_count": len(intervals_out),
        "observed_start_seconds": shown(start), "observed_end_seconds": shown(end),
        "observed_span_seconds": shown(end - start) if start is not None else None,
        "observed_covered_seconds": shown(covered),
        "coverage_interval_count": len(merged), "issue_counts": counts,
        "issues": issues, "omitted_issue_entries": all_issues - len(issues),
        "coverage_resolved": not invalid and bool(merged),
    }


def comparison(va, aa, minimum, start_limit, end_limit):
    vs, ve, v_union = va
    ass, ae, a_union = aa
    if any(x is None for x in (vs, ve, ass, ae)) or not v_union or not a_union:
        return {"resolved": False, "flags": ["observed_overlap_unresolved"]}
    start_delta = (ass - vs) * 1000
    end_delta = (ae - ve) * 1000
    span_overlap = max(Fraction(0), min(ve, ae) - max(vs, ass))
    covered_overlap = intersection_length(v_union, a_union)
    longer_span = max(ve - vs, ae - ass)
    percent = covered_overlap * 100 / longer_span if longer_span > 0 else Fraction(0)
    flags = []
    if percent < minimum:
        flags.append("observed_overlap_below_minimum")
    if abs(start_delta) > start_limit:
        flags.append("audio_video_start_delta_above_limit")
    if abs(end_delta) > end_limit:
        flags.append("audio_video_end_delta_above_limit")
    return {"resolved": True, "audio_minus_video_start_ms": shown(start_delta),
            "audio_minus_video_end_ms": shown(end_delta),
            "span_overlap_seconds": shown(span_overlap),
            "covered_overlap_seconds": shown(covered_overlap),
            "covered_overlap_percent_of_longer_span": shown(percent), "flags": flags}


def analyze(meta, video_frames, audio_frames, minimum, start_limit, end_limit, discontinuity):
    vt, vhs, vhe, vh = header(meta["video"])
    at, ahs, ahe, ah = header(meta["audio"])
    flags = []
    if vh["flags"] or ah["flags"]:
        flags.append("stream_header_review_required")
    if vt is not None:
        vi, vrep = intervals(video_frames, meta["video"], vt, "video", discontinuity)
    else:
        vi, vrep = (None, None, []), {"coverage_resolved": False, "decoded_frame_entries": len(video_frames)}
    if at is not None:
        ai, arep = intervals(audio_frames, meta["audio"], at, "audio", discontinuity)
    else:
        ai, arep = (None, None, []), {"coverage_resolved": False, "decoded_frame_entries": len(audio_frames)}
    if vrep.get("issue_counts") or arep.get("issue_counts"):
        flags.append("decoded_presentation_interval_review_required")

    for name, hs, he, observed, rep in [("video", vhs, vhe, vi, vrep), ("audio", ahs, ahe, ai, arep)]:
        start, end, _ = observed
        start_delta = (start - hs) * 1000 if start is not None and hs is not None else None
        end_delta = (end - he) * 1000 if end is not None and he is not None else None
        hflags = []
        if start_delta is not None and abs(start_delta) > start_limit:
            hflags.append("observed_start_vs_header_above_limit")
        if end_delta is not None and abs(end_delta) > end_limit:
            hflags.append("observed_end_vs_header_above_limit")
        rep["observed_minus_header_start_ms"] = shown(start_delta)
        rep["observed_minus_header_end_ms"] = shown(end_delta)
        rep["header_boundary_review_flags"] = hflags
        if hflags:
            flags.append(name + "_header_boundary_review_required")

    observed = comparison(vi, ai, minimum, start_limit, end_limit)
    observed["basis"] = "decoded_presentation_interval_union"
    flags.extend(observed["flags"])
    header_comparison = comparison((vhs, vhe, [(vhs, vhe)] if vhs is not None and vhe is not None else []),
                                   (ahs, ahe, [(ahs, ahe)] if ahs is not None and ahe is not None else []),
                                   minimum, start_limit, end_limit)
    # Header-only range overlap is a metadata estimate, not decoded coverage.
    header_comparison["basis"] = "declared_pts_header_ranges"
    header_comparison["flags"] = [
        x.replace("observed_", "header_").replace("audio_video_", "header_audio_video_", 1)
        if x.startswith("audio_video_") else x.replace("observed_", "header_")
        for x in header_comparison["flags"]
    ]
    if header_comparison["resolved"] and header_comparison["flags"]:
        flags.append("declared_header_alignment_review_required")
    return (1 if flags else 0), {
        "status": "review" if flags else "complete",
        "reason": "timeline_review_required" if flags else "declared_timeline_criteria_met",
        "container_duration_seconds": meta["container_duration_seconds"],
        "thresholds": {"min_overlap_percent": shown(minimum), "max_start_delta_ms": shown(start_limit),
                       "max_end_delta_ms": shown(end_limit), "max_discontinuity_ms": shown(discontinuity)},
        "video": {"header": vh, "observed": vrep},
        "audio": {"header": ah, "observed": arep},
        "declared_header_comparison": header_comparison,
        "observed_interval_comparison": observed,
        "flags": flags,
    }


def review(root, video, overlap, start, end, discontinuity):
    fd = None
    try:
        params = alignment_thresholds(overlap, start, end, discontinuity)
        ffprobe = shutil.which("ffprobe")
        if not ffprobe:
            raise ReviewError("ffprobe_unavailable", True)
        fd, path, before = open_video(root, video)
        meta = probe(ffprobe, fd, path)
        vf = extract_frames(ffprobe, fd, path, int(meta["video"]["index"]), MAX_FRAMES)
        af = extract_frames(ffprobe, fd, path, int(meta["audio"]["index"]), MAX_AUDIO_FRAMES)
        after = os.fstat(fd)
        if (before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (after.st_size, after.st_mtime_ns, after.st_ctime_ns):
            raise ReviewError("video_changed_during_review")
        return analyze(meta, vf, af, *params)
    except ReviewError as exc:
        return 2, {"status": "unavailable" if exc.unavailable else "invalid", "reason": exc.reason}
    except (OSError, ValueError, OverflowError, RecursionError):
        return 2, {"status": "invalid", "reason": "local_av_alignment_review_failed"}
    finally:
        if fd is not None:
            os.close(fd)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", required=True)
    p.add_argument("--video", required=True)
    p.add_argument("--min-overlap-percent", required=True)
    p.add_argument("--max-start-delta-ms", required=True)
    p.add_argument("--max-end-delta-ms", required=True)
    p.add_argument("--max-discontinuity-ms", required=True)
    a = p.parse_args(argv)
    code, report = review(a.root, a.video, a.min_overlap_percent, a.max_start_delta_ms,
                          a.max_end_delta_ms, a.max_discontinuity_ms)
    print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False))
    return code


if __name__ == "__main__":
    sys.exit(main())
