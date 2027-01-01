#!/usr/bin/env python3
"""Read-only per-channel digital sample level, rail hits, and DC review."""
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
BLOCK = 4096


class ReviewError(Exception):
    def __init__(self, reason, unavailable=False):
        super().__init__(reason)
        self.reason = reason
        self.unavailable = unavailable


def validate_thresholds(peak, minimum_rms, maximum_rms, max_clipped, max_dc):
    vals = (peak, minimum_rms, maximum_rms)
    if any(type(v) not in (int, float) or not math.isfinite(v) or not -120 <= v <= 0 for v in vals):
        raise ReviewError("invalid_dbfs_threshold")
    if minimum_rms > maximum_rms:
        raise ReviewError("inverted_rms_range")
    if type(max_clipped) is not int or not 0 <= max_clipped <= MAX_SAMPLES:
        raise ReviewError("invalid_clipped_sample_limit")
    if type(max_dc) not in (int, float) or not math.isfinite(max_dc) or not 0 <= max_dc <= 1:
        raise ReviewError("invalid_dc_limit")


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
        return (b - 128 for b in raw)
    if width in (2, 4):
        values = array.array("h" if width == 2 else "i")
        if values.itemsize == width:
            values.frombytes(raw)
            if sys.byteorder != "little":
                values.byteswap()
            return iter(values)
        return (int.from_bytes(raw[i:i + width], "little", signed=True)
                for i in range(0, len(raw), width))

    def packed24():
        for i in range(0, len(raw), 3):
            v = raw[i] | raw[i + 1] << 8 | raw[i + 2] << 16
            yield v - 0x1000000 if v & 0x800000 else v
    return packed24()


def dbfs(amplitude):
    return 20.0 * math.log10(amplitude) if amplitude > 0 else None


def shown(value):
    # Compare thresholds using unrounded values; round only report presentation.
    return None if value is None else round(value, 9)


def analyze_wave(handle, peak_limit, minimum_rms, maximum_rms, clip_limit, dc_limit):
    try:
        with wave.open(handle, "rb") as source:
            channels, width, rate, frames = (source.getnchannels(), source.getsampwidth(),
                                            source.getframerate(), source.getnframes())
            if source.getcomptype() != "NONE":
                raise ReviewError("unsupported_non_pcm_wave")
            if not 1 <= channels <= 8 or width not in (1, 2, 3, 4) or not 8000 <= rate <= 96000:
                raise ReviewError("unsupported_pcm_format")
            if frames <= 0 or frames > rate * MAX_DURATION or frames * channels > MAX_SAMPLES:
                raise ReviewError("audio_duration_or_sample_bounds_exceeded")
            sums = [0] * channels
            squares = [0] * channels
            peaks = [0] * channels
            low_rail = [0] * channels
            high_rail = [0] * channels
            scale = 1 << (width * 8 - 1)
            position = 0
            while position < frames:
                count = min(BLOCK, frames - position)
                raw = source.readframes(count)
                if len(raw) != count * channels * width:
                    raise ReviewError("truncated_pcm_data")
                for index, value in enumerate(sample_values(raw, width)):
                    channel = index % channels
                    sums[channel] += value
                    squares[channel] += value * value
                    peaks[channel] = max(peaks[channel], abs(value))
                    if value == -scale:
                        low_rail[channel] += 1
                    if value == scale - 1:
                        high_rail[channel] += 1
                position += count
    except (wave.Error, EOFError, OSError, ValueError, OverflowError):
        raise ReviewError("invalid_or_unsupported_wave")

    details = []
    flags_count = 0
    for i in range(channels):
        peak = peaks[i] / scale
        rms = math.sqrt(squares[i] / frames) / scale
        peak_db = dbfs(peak)
        rms_db = dbfs(rms)
        dc = sums[i] / (frames * scale)
        clipped = low_rail[i] + high_rail[i]
        flags = []
        if peak_db is not None and peak_db > peak_limit:
            flags.append("sample_peak_above_limit")
        if rms_db is None or rms_db < minimum_rms:
            flags.append("rms_below_minimum")
        if rms_db is not None and rms_db > maximum_rms:
            flags.append("rms_above_maximum")
        if clipped > clip_limit:
            flags.append("digital_rail_hits_above_limit")
        if abs(dc) > dc_limit:
            flags.append("absolute_dc_above_limit")
        flags_count += len(flags)
        details.append({"channel": i + 1, "sample_peak_linear": shown(peak),
                        "sample_peak_dbfs": shown(peak_db),
                        "rms_linear": shown(rms), "rms_dbfs": shown(rms_db),
                        "clipped_sample_count": clipped,
                        "negative_rail_sample_count": low_rail[i],
                        "positive_rail_sample_count": high_rail[i],
                        "dc_offset_normalized": shown(dc), "flags": flags})
    return (1 if flags_count else 0), {
        "status": "review" if flags_count else "complete",
        "reason": "declared_threshold_flagged" if flags_count else "no_declared_threshold_exceedance",
        "media": {"sample_rate_hz": rate, "channels": channels, "bits_per_sample": width * 8,
                  "frames": frames, "duration_seconds": round(frames / rate, 6)},
        "thresholds": {"max_sample_peak_dbfs": peak_limit, "min_rms_dbfs": minimum_rms,
                       "max_rms_dbfs": maximum_rms, "max_clipped_samples_per_channel": clip_limit,
                       "max_abs_dc_normalized": dc_limit},
        "channels": details,
        "summary": {"flagged_channels": sum(bool(c["flags"]) for c in details),
                    "flags": flags_count, "total_digital_rail_hits": sum(low_rail) + sum(high_rail)}
    }


def review(root, relative, peak_limit, minimum_rms, maximum_rms, clip_limit, dc_limit):
    fd = None
    handle = None
    try:
        validate_thresholds(peak_limit, minimum_rms, maximum_rms, clip_limit, dc_limit)
        fd, before = open_wave(root, relative)
        handle = os.fdopen(fd, "rb", closefd=False)
        code, report = analyze_wave(handle, peak_limit, minimum_rms, maximum_rms, clip_limit, dc_limit)
        after = os.fstat(fd)
        if (before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (after.st_size, after.st_mtime_ns, after.st_ctime_ns):
            raise ReviewError("wave_changed_during_review")
        return code, report
    except ReviewError as exc:
        return 2, {"status": "unavailable" if exc.unavailable else "invalid", "reason": exc.reason}
    except (OSError, ValueError):
        return 2, {"status": "invalid", "reason": "local_wave_read_failed"}
    finally:
        if handle is not None:
            handle.close()
        if fd is not None:
            os.close(fd)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", required=True)
    p.add_argument("--wave", required=True)
    p.add_argument("--max-peak-dbfs", required=True, type=float)
    p.add_argument("--min-rms-dbfs", required=True, type=float)
    p.add_argument("--max-rms-dbfs", required=True, type=float)
    p.add_argument("--max-clipped-samples", required=True, type=int)
    p.add_argument("--max-abs-dc", required=True, type=float)
    a = p.parse_args(argv)
    code, result = review(a.root, a.wave, a.max_peak_dbfs, a.min_rms_dbfs,
                          a.max_rms_dbfs, a.max_clipped_samples, a.max_abs_dc)
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
    return code


if __name__ == "__main__":
    sys.exit(main())
