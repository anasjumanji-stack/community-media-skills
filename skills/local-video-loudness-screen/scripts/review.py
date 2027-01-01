#!/usr/bin/env python3
"""Read-only offline FFmpeg EBU R128 integrated and estimated true-peak screen."""
import argparse
from decimal import Decimal, InvalidOperation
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
MAX_DURATION = 600.0
MIN_DURATION = 1.0
MAX_AUDIO_SAMPLES = 96_000_000
PROBE_TIMEOUT = 15
MEASURE_TIMEOUT = 90
MAX_PROBE_BYTES = 65_536
MAX_LOG_BYTES = 1_048_576
MAX_PROGRESS_BYTES = 262_144

class ReviewError(Exception):
    def __init__(self, reason, unavailable=False):
        super().__init__(reason)
        self.reason = reason
        self.unavailable = unavailable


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


def dec_threshold(value, low, high, reason):
    if type(value) is not str or not re.fullmatch(r"[+-]?[0-9]{1,3}(?:\.[0-9])?", value):
        raise ReviewError(reason)
    try:
        d = Decimal(value)
    except InvalidOperation:
        raise ReviewError(reason)
    if not Decimal(low) <= d <= Decimal(high):
        raise ReviewError(reason)
    return d


def thresholds(minimum, maximum, peak):
    lo = dec_threshold(minimum, "-70", "20", "invalid_min_integrated_lufs")
    hi = dec_threshold(maximum, "-70", "20", "invalid_max_integrated_lufs")
    tp = dec_threshold(peak, "-60", "6", "invalid_max_true_peak_dbtp")
    if lo > hi:
        raise ReviewError("inverted_loudness_range")
    return lo, hi, tp


def bounded_local(args, fd, out_limit, err_limit, timeout):
    """Cap both pipes during execution; never expose raw media metadata or logs."""
    proc = None
    selector = selectors.DefaultSelector()
    output, errors = bytearray(), bytearray()
    deadline = time.monotonic() + timeout
    try:
        os.lseek(fd, 0, os.SEEK_SET)
        proc = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, pass_fds=(fd,))
        selector.register(proc.stdout, selectors.EVENT_READ, (output, out_limit))
        selector.register(proc.stderr, selectors.EVENT_READ, (errors, err_limit))
        while selector.get_map():
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise ReviewError("local_measurement_timeout")
            events = selector.select(remaining)
            if not events:
                raise ReviewError("local_measurement_timeout")
            for key, _ in events:
                buf, limit = key.data
                chunk = os.read(key.fileobj.fileno(), min(65_536, limit - len(buf) + 1))
                if not chunk:
                    selector.unregister(key.fileobj)
                    continue
                buf.extend(chunk)
                if len(buf) > limit:
                    raise ReviewError("local_measurement_output_limit")
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise ReviewError("local_measurement_timeout")
        try:
            code = proc.wait(timeout=remaining)
        except subprocess.TimeoutExpired:
            raise ReviewError("local_measurement_timeout")
        return code, bytes(output), bytes(errors)
    except OSError:
        raise ReviewError("local_decoder_unavailable", True)
    finally:
        selector.close()
        if proc is not None:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
            if proc.stdout is not None:
                proc.stdout.close()
            if proc.stderr is not None:
                proc.stderr.close()


def input_options():
    return ["-max_alloc", "67108864", "-protocol_whitelist", "file,pipe", "-f", "mov",
            "-enable_drefs", "0", "-use_absolute_path", "0", "-threads", "2"]


def probe(ffprobe, fd, path):
    args = [ffprobe, "-v", "error"] + input_options() + [
        "-show_entries",
        "stream=index,codec_type,sample_rate,channels,duration:stream_disposition=attached_pic:format=format_name,duration",
        "-of", "json", "-i", path]
    code, raw, error = bounded_local(args, fd, MAX_PROBE_BYTES, MAX_PROBE_BYTES, PROBE_TIMEOUT)
    if code or error:
        raise ReviewError("mp4_probe_failed")
    try:
        obj = json.loads(raw)
        if "mp4" not in obj["format"]["format_name"].split(","):
            raise ValueError()
        video = [s for s in obj["streams"]
                 if s.get("codec_type") == "video" and not s.get("disposition", {}).get("attached_pic", 0)]
        audio = [s for s in obj["streams"] if s.get("codec_type") == "audio"]
        if not video:
            raise ReviewError("missing_video_stream")
        if len(audio) != 1:
            raise ReviewError("ambiguous_or_missing_audio_stream")
        a = audio[0]
        index, rate, channels = int(a["index"]), int(a["sample_rate"]), int(a["channels"])
        duration = float(a["duration"])
        container_duration = float(obj["format"]["duration"])
    except (KeyError, TypeError, ValueError, json.JSONDecodeError):
        raise ReviewError("mp4_probe_failed")
    if (index < 0 or not 1 <= channels <= 8 or not 8000 <= rate <= 192000
            or not math.isfinite(duration) or not MIN_DURATION <= duration <= MAX_DURATION
            or not math.isfinite(container_duration) or not 0 < container_duration <= MAX_DURATION
            or duration * rate * channels > MAX_AUDIO_SAMPLES):
        raise ReviewError("audio_media_bounds_or_duration_exceeded")
    return {"audio_stream_index": index, "sample_rate_hz": rate, "channels": channels,
            "declared_audio_duration_seconds": duration,
            "declared_container_duration_seconds": container_duration}


def measure(ffmpeg, fd, path, stream_index):
    args = [ffmpeg, "-nostdin", "-hide_banner", "-nostats", "-loglevel", "info", "-xerror"]
    args += input_options() + ["-i", path, "-map", f"0:{stream_index}", "-vn", "-sn", "-dn",
                              "-af", "ebur128=peak=true:framelog=verbose",
                              "-stats_period", "0.5", "-progress", "pipe:1", "-f", "null", "-"]
    code, progress, log = bounded_local(args, fd, MAX_PROGRESS_BYTES, MAX_LOG_BYTES, MEASURE_TIMEOUT)
    if code:
        if re.search(rb"(?i)(?:no such filter|filter not found|unknown filter)[^\r\n]*ebur128", log):
            raise ReviewError("ebur128_filter_unavailable", True)
        raise ReviewError("ebur128_measurement_failed_or_incomplete")
    return parse_summary(log, progress)


def decimal_reading(value):
    if value.lower() in ("-inf", "+inf", "inf"):
        return None
    try:
        d = Decimal(value)
    except InvalidOperation:
        raise ReviewError("invalid_ebur128_reading")
    if not d.is_finite() or abs(d) > 200:
        raise ReviewError("invalid_ebur128_reading")
    return d


def parse_summary(log, progress):
    # FFmpeg logs include input metadata; parse only the ebur128 summary, never return logs.
    text = log.decode("utf-8", errors="replace")
    matches = list(re.finditer(r"(?m)^\[Parsed_ebur128_\d+\s+@\s+[^\]\r\n]+\]\s+Summary:\s*$", text))
    if len(matches) != 1:
        raise ReviewError("missing_or_multiple_ebur128_summaries")
    body = text[matches[0].end():]
    # Only allow the first filter summary block, not another log message or per-frame report.
    body = re.split(r"(?m)^\[", body, maxsplit=1)[0]
    i = re.search(r"(?m)^\s*Integrated loudness:\s*\n\s*I:\s*([+-]?(?:[0-9]+(?:\.[0-9]+)?|inf))\s+LUFS\s*$", body, re.IGNORECASE)
    p = re.search(r"(?m)^\s*True peak:\s*\n\s*Peak:\s*([+-]?(?:[0-9]+(?:\.[0-9]+)?|inf))\s+dBFS\s*$", body, re.IGNORECASE)
    if i is None or p is None:
        raise ReviewError("missing_integrated_or_true_peak_measurement")
    integrated = decimal_reading(i.group(1))
    true_peak = decimal_reading(p.group(1))

    # -progress is a structured completion marker; out_time_us is output
    # timestamp evidence, not a ground truth measurement of sample duration.
    lines = progress.decode("ascii", errors="replace").splitlines()
    if not lines or lines[-1].strip() != "progress=end":
        raise ReviewError("missing_ffmpeg_completion_marker")
    times = [line.split("=", 1)[1] for line in lines if line.startswith("out_time_us=")]
    if not times or not re.fullmatch(r"[0-9]{1,15}", times[-1]):
        raise ReviewError("missing_decoded_output_time")
    seconds = int(times[-1]) / 1_000_000
    if not 0 < seconds <= MAX_DURATION + 2:
        raise ReviewError("decoded_output_time_out_of_bounds")
    return integrated, true_peak, seconds


def screen(integrated, true_peak, output_time, meta, minimum, maximum, peak):
    flags = []
    integrated_valid = integrated is not None and integrated > Decimal("-70")
    if not integrated_valid:
        flags.append("integrated_measurement_inconclusive_at_gate_floor_or_nonfinite")
    elif integrated < minimum:
        flags.append("integrated_below_minimum")
    elif integrated > maximum:
        flags.append("integrated_above_maximum")
    if true_peak is None:
        flags.append("true_peak_nonfinite_or_quiet")
    elif true_peak > peak:
        flags.append("estimated_true_peak_above_limit")
    # A short or surprisingly long decoded stream relative to declared metadata
    # warrants review rather than treating it as a full-stream measurement.
    declared = meta["declared_audio_duration_seconds"]
    if output_time < MIN_DURATION:
        flags.append("decoded_output_time_too_short")
    if abs(output_time - declared) > max(.5, .05 * declared):
        flags.append("decoded_output_time_differs_from_declared_duration")
    shown = lambda x: float(x) if x is not None else None
    return (1 if flags else 0), {
        "status": "review" if flags else "complete",
        "reason": "declared_screen_criteria_flagged" if flags else "no_declared_threshold_flag",
        "media": meta, "decoded_output_time_seconds": round(output_time, 6),
        "measurement": {"integrated_lufs_reported": shown(integrated),
                        "integrated_measurement_above_gate_floor": integrated_valid,
                        "ffmpeg_estimated_true_peak_dbfs_reported": shown(true_peak)},
        "thresholds": {"min_integrated_lufs": float(minimum), "max_integrated_lufs": float(maximum),
                       "max_estimated_true_peak_dbtp": float(peak)},
        "flags": flags,
    }


def review(root, video, minimum, maximum, max_peak):
    fd = None
    try:
        lo, hi, tp = thresholds(minimum, maximum, max_peak)
        ffmpeg, ffprobe = shutil.which("ffmpeg"), shutil.which("ffprobe")
        if not ffmpeg or not ffprobe:
            raise ReviewError("ffmpeg_or_ffprobe_unavailable", True)
        fd, path, before = open_video(root, video)
        meta = probe(ffprobe, fd, path)
        integrated, true_peak, out_time = measure(ffmpeg, fd, path, meta["audio_stream_index"])
        after = os.fstat(fd)
        if (before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (after.st_size, after.st_mtime_ns, after.st_ctime_ns):
            raise ReviewError("video_changed_during_review")
        return screen(integrated, true_peak, out_time, meta, lo, hi, tp)
    except ReviewError as exc:
        return 2, {"status": "unavailable" if exc.unavailable else "invalid", "reason": exc.reason}
    except (OSError, ValueError, OverflowError, RecursionError):
        return 2, {"status": "invalid", "reason": "local_loudness_measurement_failed"}
    finally:
        if fd is not None:
            os.close(fd)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", required=True)
    p.add_argument("--video", required=True)
    p.add_argument("--min-integrated-lufs", required=True)
    p.add_argument("--max-integrated-lufs", required=True)
    p.add_argument("--max-true-peak-dbtp", required=True)
    a = p.parse_args(argv)
    code, result = review(a.root, a.video, a.min_integrated_lufs, a.max_integrated_lufs,
                          a.max_true_peak_dbtp)
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
    return code


if __name__ == "__main__":
    sys.exit(main())
