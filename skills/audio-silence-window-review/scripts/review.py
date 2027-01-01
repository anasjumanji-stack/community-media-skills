#!/usr/bin/env python3
"""Read one authorized PCM WAV and report quiet windows; never edit audio."""
import argparse
import array
import json
import math
import os
from pathlib import Path
import stat
import sys
import wave

MAX_FILE = 128 * 1024 * 1024
MAX_DURATION = 600
MAX_SAMPLES = 32_000_000
MAX_WINDOWS = 20_000
MIN_RATE = 8000
MAX_RATE = 96_000


class ReviewError(Exception):
    def __init__(self, reason, unavailable=False):
        super().__init__(reason)
        self.reason = reason
        self.unavailable = unavailable


def parameters(threshold, window_ms, min_gap_ms):
    if not isinstance(threshold, (int, float)) or isinstance(threshold, bool) or not math.isfinite(threshold) or not -100 <= threshold <= -1:
        raise ReviewError("invalid_rms_threshold")
    if type(window_ms) is not int or not 10 <= window_ms <= 1000:
        raise ReviewError("invalid_window_ms")
    if type(min_gap_ms) is not int or not 0 <= min_gap_ms <= 60_000:
        raise ReviewError("invalid_minimum_gap_ms")


def open_root(root):
    if os.name != "posix" or not hasattr(os, "O_DIRECTORY") or not hasattr(os, "O_NOFOLLOW"):
        raise ReviewError("safe_local_open_unavailable", True)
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


def open_wave(root, relative):
    relative = os.fspath(relative)
    p = Path(relative)
    if p.is_absolute() or not p.parts or any(part in ("", ".", "..") or part.startswith(".") for part in p.parts) or p.suffix.lower() != ".wav" or "\\" in relative or ":" in relative:
        raise ReviewError("invalid_relative_wave_path")
    directory = open_root(root)
    fd = None
    try:
        for part in p.parts[:-1]:
            new = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=directory)
            os.close(directory)
            directory = new
        # Nonblocking open avoids waiting on a named pipe; fstat rejects it.
        fd = os.open(p.parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or not 1 <= info.st_size <= MAX_FILE:
            raise ReviewError("not_regular_or_size_out_of_bounds")
        return fd, info
    except (OSError, ValueError):
        if fd is not None:
            os.close(fd)
        raise ReviewError("invalid_or_symlink_wave_path")
    except ReviewError:
        if fd is not None:
            os.close(fd)
        raise
    finally:
        os.close(directory)


def sample_values(raw, width):
    if width == 1:
        # PCM 8-bit samples are unsigned, with digital zero at 128.
        return (b - 128 for b in raw)
    if width in (2, 4):
        code = "h" if width == 2 else "i"
        values = array.array(code)
        if values.itemsize == width:
            values.frombytes(raw)
            if sys.byteorder != "little":
                values.byteswap()
            return iter(values)
        return (int.from_bytes(raw[i:i + width], "little", signed=True)
                for i in range(0, len(raw), width))
    # Signed packed 24-bit little-endian PCM.
    def packed24():
        for i in range(0, len(raw), 3):
            v = raw[i] | raw[i + 1] << 8 | raw[i + 2] << 16
            yield v - 0x1000000 if v & 0x800000 else v
    return packed24()


def max_channel_mean_square(raw, width, channels, frame_count):
    sums = [0] * channels
    for i, value in enumerate(sample_values(raw, width)):
        sums[i % channels] += value * value
    full_scale = 1 << (width * 8 - 1)
    return max(sums) / (frame_count * full_scale * full_scale)


def interval(start, end, rate):
    return {"start_frame": start, "end_frame_exclusive": end,
            "start_seconds": round(start / rate, 6),
            "end_seconds": round(end / rate, 6),
            "duration_ms": round((end - start) * 1000 / rate, 6)}


def analyze_wave(handle, threshold, window_ms, min_gap_ms):
    try:
        with wave.open(handle, "rb") as source:
            channels, width, rate, frames = (source.getnchannels(), source.getsampwidth(),
                                            source.getframerate(), source.getnframes())
            if source.getcomptype() != "NONE":
                raise ReviewError("unsupported_non_pcm_wave")
            if not 1 <= channels <= 8 or width not in (1, 2, 3, 4) or not MIN_RATE <= rate <= MAX_RATE:
                raise ReviewError("unsupported_pcm_format")
            if frames <= 0 or frames > rate * MAX_DURATION or frames * channels > MAX_SAMPLES:
                raise ReviewError("audio_duration_or_sample_bounds_exceeded")
            # Half-up integer rounding, unlike banker's rounding on a .5 frame.
            step = (rate * window_ms + 500) // 1000
            if step <= 0 or (frames + step - 1) // step > MAX_WINDOWS:
                raise ReviewError("window_count_bounds_exceeded")
            sample_size = width * channels
            threshold_sq = 10.0 ** (threshold / 10.0)
            quiet = []
            position = 0
            quiet_start = None
            quiet_windows = 0
            active_windows = 0
            first_active = None
            last_active_end = None
            while position < frames:
                count = min(step, frames - position)
                raw = source.readframes(count)
                if len(raw) != count * sample_size:
                    raise ReviewError("truncated_pcm_data")
                is_quiet = max_channel_mean_square(raw, width, channels, count) <= threshold_sq
                if is_quiet:
                    quiet_windows += 1
                    if quiet_start is None:
                        quiet_start = position
                else:
                    active_windows += 1
                    if quiet_start is not None:
                        quiet.append((quiet_start, position))
                        quiet_start = None
                    if first_active is None:
                        first_active = position
                    last_active_end = position + count
                position += count
            if quiet_start is not None:
                quiet.append((quiet_start, frames))
    except (wave.Error, EOFError, OSError, ValueError, OverflowError):
        raise ReviewError("invalid_or_unsupported_wave")

    meta = {
        "sample_rate_hz": rate, "channels": channels, "bits_per_sample": width * 8,
        "frames": frames, "duration_seconds": round(frames / rate, 6),
        "threshold_dbfs": threshold, "window_ms_requested": window_ms,
        "window_frames": step, "window_ms_actual": round(step * 1000 / rate, 6),
        "minimum_internal_gap_ms": min_gap_ms,
        "quiet_windows": quiet_windows, "active_windows": active_windows,
        "channel_rule": "all_channels_at_or_below_threshold",
    }
    if first_active is None:
        return 1, {"status": "review", "reason": "all_windows_quiet",
                   "analysis": meta, "estimated_onset_seconds": None,
                   "leading_quiet": None, "trailing_quiet": None,
                   "all_quiet": interval(0, frames, rate), "internal_gaps": [],
                   "internal_gap_count": 0, "flagged_internal_gap_count": 0}
    leading = interval(0, first_active, rate)
    trailing = interval(last_active_end, frames, rate)
    gaps = []
    for start, end in quiet:
        if start == 0 or end == frames:
            continue
        # Compare using whole frames to avoid ambiguity from rounded output ms.
        flagged = (end - start) * 1000 >= min_gap_ms * rate
        item = interval(start, end, rate)
        item["flagged"] = flagged
        gaps.append(item)
    flagged_count = sum(g["flagged"] for g in gaps)
    code = 1 if flagged_count else 0
    return code, {"status": "review" if flagged_count else "complete",
                  "reason": "internal_quiet_interval_flagged" if flagged_count else "no_flagged_internal_interval",
                  "analysis": meta, "estimated_onset_seconds": leading["end_seconds"],
                  "leading_quiet": leading, "trailing_quiet": trailing, "all_quiet": None,
                  "internal_gaps": gaps, "internal_gap_count": len(gaps),
                  "flagged_internal_gap_count": flagged_count}


def review(root, relative, threshold, window_ms, min_gap_ms):
    fd = None
    handle = None
    try:
        parameters(threshold, window_ms, min_gap_ms)
        fd, before = open_wave(root, relative)
        # wave handles ordinary PCM parsing. We retain ownership of the descriptor.
        handle = os.fdopen(fd, "rb", closefd=False)
        code, report = analyze_wave(handle, threshold, window_ms, min_gap_ms)
        after = os.fstat(fd)
        if (before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (after.st_size, after.st_mtime_ns, after.st_ctime_ns):
            raise ReviewError("wave_changed_during_review")
        return code, report
    except ReviewError as exc:
        return 2, {"status": "unavailable" if exc.unavailable else "invalid",
                   "reason": exc.reason}
    except (OSError, ValueError):
        return 2, {"status": "invalid", "reason": "local_wave_read_failed"}
    finally:
        if handle is not None:
            handle.close()
        if fd is not None:
            os.close(fd)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", required=True, help="explicit authorized local project root")
    p.add_argument("--wave", required=True, help="relative PCM WAV within root")
    p.add_argument("--threshold-dbfs", required=True, type=float)
    p.add_argument("--window-ms", required=True, type=int)
    p.add_argument("--min-gap-ms", required=True, type=int)
    a = p.parse_args(argv)
    code, result = review(a.root, a.wave, a.threshold_dbfs, a.window_ms, a.min_gap_ms)
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
    return code


if __name__ == "__main__":
    sys.exit(main())
