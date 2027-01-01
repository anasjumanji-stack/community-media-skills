#!/usr/bin/env python3
"""Bounded, offline, read-only selected-window signed PCM correlation."""
import argparse
import array
from contextlib import ExitStack
import json
import math
import os
from pathlib import Path
import stat
import statistics
import sys
import wave

MAX_FILE = 128 * 1024 * 1024
MAX_DURATION = 600
MAX_SAMPLES = 32_000_000
TARGET_RATE = 800
MAX_WORK = 10_000_000
MIN_VARIANCE = 1e-12
AMBIGUITY_MARGIN = .005
AMBIGUITY_BLOCK_DISTANCE = 2


class ReviewError(Exception):
    def __init__(self, reason, unavailable=False):
        super().__init__(reason)
        self.reason = reason
        self.unavailable = unavailable


def valid_number(value, lo, hi):
    return (type(value) in (int, float) and math.isfinite(value) and lo <= value <= hi)


def validate_parameters(times, window, max_lag, min_corr, max_drift, max_delta):
    if not 2 <= len(times) <= 5 or any(not valid_number(t, 0, MAX_DURATION) for t in times):
        raise ReviewError("invalid_reference_times")
    if type(window) is not int or not 100 <= window <= 1000:
        raise ReviewError("invalid_window_ms")
    if any(b - a + 1e-12 < window / 1000 for a, b in zip(times, times[1:])):
        raise ReviewError("reference_windows_not_increasing_nonoverlapping")
    if type(max_lag) is not int or not 0 <= max_lag <= 250:
        raise ReviewError("invalid_max_lag_ms")
    if not valid_number(min_corr, 0, 1):
        raise ReviewError("invalid_min_correlation")
    if not valid_number(max_drift, 0, 500):
        raise ReviewError("invalid_max_drift_ms")
    if not valid_number(max_delta, 0, 60_000):
        raise ReviewError("invalid_max_duration_delta_ms")


def open_root(root):
    if os.name != "posix" or not hasattr(os, "O_NOFOLLOW") or not hasattr(os, "O_DIRECTORY"):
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


def parameters(source):
    channels, width, rate, frames = (source.getnchannels(), source.getsampwidth(),
                                    source.getframerate(), source.getnframes())
    if source.getcomptype() != "NONE" or not 1 <= channels <= 4 or width not in (1, 2, 3, 4) or not 8000 <= rate <= 96000:
        raise ReviewError("unsupported_pcm_format")
    if frames <= 0 or frames > rate * MAX_DURATION or frames * channels > MAX_SAMPLES:
        raise ReviewError("audio_duration_or_sample_bounds_exceeded")
    source.setpos(frames - 1)
    if len(source.readframes(1)) != channels * width:
        raise ReviewError("truncated_pcm_data")
    return channels, width, rate, frames


def sample_values(raw, width):
    if width == 1:
        return (b - 128 for b in raw)
    if width in (2, 4):
        vals = array.array("h" if width == 2 else "i")
        if vals.itemsize == width:
            vals.frombytes(raw)
            if sys.byteorder != "little":
                vals.byteswap()
            return iter(vals)
        return (int.from_bytes(raw[i:i + width], "little", signed=True)
                for i in range(0, len(raw), width))

    def packed24():
        for i in range(0, len(raw), 3):
            v = raw[i] | raw[i + 1] << 8 | raw[i + 2] << 16
            yield v - 0x1000000 if v & 0x800000 else v
    return packed24()


def block_values(source, start, blocks, group, channels, width):
    # Read a limited contiguous region. No change to either original file.
    frames = blocks * group
    source.setpos(start)
    raw = source.readframes(frames)
    if len(raw) != frames * channels * width:
        raise ReviewError("truncated_pcm_window")
    out = [[] for _ in range(channels)]
    values = iter(sample_values(raw, width))
    denominator = group * (1 << (width * 8 - 1))
    for _ in range(blocks):
        sums = [0] * channels
        for _ in range(group):
            for c in range(channels):
                sums[c] += next(values)
        for c in range(channels):
            out[c].append(sums[c] / denominator)
    return out


def prefix(channel):
    sums = [0.0]
    squares = [0.0]
    for f in channel:
        sums.append(sums[-1] + f)
        squares.append(squares[-1] + f * f)
    return sums, squares


def correlate(reference, candidate, count):
    # Per-channel centering avoids cancellation when stereo channels have opposite polarity.
    channels = len(reference)
    n = len(reference[0])
    centered = []
    ref_energy = 0.0
    for channel in reference:
        mean = math.fsum(channel) / n
        arr = [x - mean for x in channel]
        centered.append(arr)
        ref_energy += math.fsum(x * x for x in arr)
    if ref_energy / (n * channels) <= MIN_VARIANCE:
        return None, "reference_uninformative"
    prefixes = [prefix(c) for c in candidate]
    scores = []
    for offset in range(count):
        energy = 0.0
        dot = 0.0
        for c in range(channels):
            sums, squares = prefixes[c]
            total = sums[offset + n] - sums[offset]
            var = squares[offset + n] - squares[offset] - total * total / n
            energy += max(0.0, var)
            # The reference is centered; subtracting candidate mean is algebraically optional.
            mean = total / n
            series, ref = candidate[c], centered[c]
            dot += math.fsum(x * (y - mean) for x, y in zip(ref, series[offset:offset + n]))
        if energy / (n * channels) <= MIN_VARIANCE:
            continue
        value = max(-1.0, min(1.0, dot / math.sqrt(ref_energy * energy)))
        scores.append((offset, value))
    if not scores:
        return None, "candidate_uninformative"
    return scores, None


def analyze(ref, cand, times, window_ms, max_lag_ms, min_corr, max_drift, max_delta):
    cr, wr, rate, nr = parameters(ref)
    cc, wc, rc, nc = parameters(cand)
    if (cr, wr, rate) != (cc, wc, rc):
        return 1, {"status": "review", "reason": "pcm_parameters_differ",
                   "reference_format": {"channels": cr, "bits": wr * 8, "sample_rate_hz": rate},
                   "candidate_format": {"channels": cc, "bits": wc * 8, "sample_rate_hz": rc}}
    group = max(1, (rate + TARGET_RATE // 2) // TARGET_RATE)
    n = (rate * window_ms) // (1000 * group)
    used = n * group
    lag_limit = (rate * max_lag_ms) // (1000 * group)
    step_ms = group * 1000.0 / rate
    starts = [round(t * rate) for t in times]
    if n < 2 or any(start + used > nr for start in starts):
        raise ReviewError("reference_window_outside_audio")
    windows = []
    work = 0
    for start in starts:
        # Candidate start = reference start + integer block lag.
        lo = max(-lag_limit, (-start + group - 1) // group)
        hi = min(lag_limit, (nc - start - used) // group)
        count = max(0, hi - lo + 1)
        work += count * n * cr
        windows.append((start, lo, hi, count))
    if work > MAX_WORK:
        raise ReviewError("correlation_work_budget_exceeded")

    report_windows = []
    reliable = []
    for requested_time, (start, lo, hi, count) in zip(times, windows):
        entry = {"reference_start_requested_seconds": requested_time,
                 "reference_start_frame": start, "reference_window_frames": used, "flags": []}
        if count <= 0:
            entry["flags"].append("candidate_window_outside_audio")
            report_windows.append(entry)
            continue
        a = block_values(ref, start, n, group, cr, wr)
        b = block_values(cand, start + lo * group, n + count - 1, group, cr, wr)
        scores, failure = correlate(a, b, count)
        if failure:
            entry["flags"].append(failure)
            report_windows.append(entry)
            continue
        # Prefer smaller absolute lag only for exact numeric ties; such distant ties
        # are still reported as ambiguous below.
        index, best = max(scores, key=lambda v: (v[1], -abs(v[0] + lo)))
        lag = index + lo
        alternatives = [score for idx, score in scores if abs(idx - index) > AMBIGUITY_BLOCK_DISTANCE]
        nearest_competitor = max(alternatives) if alternatives else None
        entry.update({"best_lag_ms": round(lag * step_ms, 6),
                      "signed_correlation": round(best, 9),
                      "candidate_start_frame": start + lag * group,
                      "searched_lag_min_ms": round(lo * step_ms, 6),
                      "searched_lag_max_ms": round(hi * step_ms, 6),
                      "separated_runner_up_correlation": round(nearest_competitor, 9) if nearest_competitor is not None else None})
        if best < min_corr:
            entry["flags"].append("correlation_below_minimum")
        if nearest_competitor is not None and nearest_competitor >= min_corr and best - nearest_competitor <= AMBIGUITY_MARGIN:
            entry["flags"].append("ambiguous_separated_lag_peaks")
        if max_lag_ms > 0 and (lag == lo or lag == hi):
            entry["flags"].append("best_lag_at_search_edge")
        if not entry["flags"]:
            reliable.append(lag)
        report_windows.append(entry)

    total_delta = (nc - nr) * 1000.0 / rate
    spread = (max(reliable) - min(reliable)) * step_ms if len(reliable) >= 2 else None
    flags = []
    if any(w["flags"] for w in report_windows):
        flags.append("window_review_required")
    if spread is None:
        flags.append("insufficient_reliable_windows")
    elif spread > max_drift:
        flags.append("lag_spread_above_limit")
    if abs(total_delta) > max_delta:
        flags.append("duration_difference_above_limit")
    result = {
        "status": "review" if flags else "complete",
        "reason": "declared_criteria_flagged" if flags else "selected_window_criteria_met",
        "format": {"channels": cr, "bits_per_sample": wr * 8, "sample_rate_hz": rate},
        "reference_duration_seconds": round(nr / rate, 6),
        "candidate_duration_seconds": round(nc / rate, 6),
        "candidate_minus_reference_duration_ms": round(total_delta, 6),
        "analysis_block_frames": group, "lag_step_ms": round(step_ms, 6),
        "actual_window_ms": round(used * 1000 / rate, 6),
        "thresholds": {"max_lag_ms": max_lag_ms, "minimum_signed_correlation": min_corr,
                       "max_lag_spread_ms": max_drift, "max_duration_delta_ms": max_delta},
        "reliable_windows": len(reliable),
        "median_reliable_lag_ms": round(statistics.median(reliable) * step_ms, 6) if reliable else None,
        "reliable_lag_spread_ms": round(spread, 6) if spread is not None else None,
        "flags": flags, "windows": report_windows,
    }
    return (1 if flags else 0), result


def review(root, reference, candidate, times, window, max_lag, min_corr, max_drift, max_delta):
    try:
        validate_parameters(times, window, max_lag, min_corr, max_drift, max_delta)
        with ExitStack() as stack:
            a, ai = open_wave(root, reference)
            stack.callback(os.close, a)
            b, bi = open_wave(root, candidate)
            stack.callback(os.close, b)
            if (ai.st_dev, ai.st_ino) == (bi.st_dev, bi.st_ino):
                raise ReviewError("reference_and_candidate_same_file")
            ah = stack.enter_context(os.fdopen(a, "rb", closefd=False))
            bh = stack.enter_context(os.fdopen(b, "rb", closefd=False))
            aw = stack.enter_context(wave.open(ah, "rb"))
            bw = stack.enter_context(wave.open(bh, "rb"))
            code, result = analyze(aw, bw, times, window, max_lag, min_corr, max_drift, max_delta)
            for descriptor, before in [(a, ai), (b, bi)]:
                after = os.fstat(descriptor)
                if (before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (after.st_size, after.st_mtime_ns, after.st_ctime_ns):
                    raise ReviewError("wave_changed_during_review")
            return code, result
    except ReviewError as exc:
        return 2, {"status": "unavailable" if exc.unavailable else "invalid", "reason": exc.reason}
    except (wave.Error, EOFError, OSError, ValueError, OverflowError, StopIteration):
        return 2, {"status": "invalid", "reason": "invalid_or_unreadable_pcm_wave"}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", required=True)
    p.add_argument("--reference", required=True)
    p.add_argument("--candidate", required=True)
    p.add_argument("--times", nargs="+", type=float, required=True)
    p.add_argument("--window-ms", required=True, type=int)
    p.add_argument("--max-lag-ms", required=True, type=int)
    p.add_argument("--min-correlation", required=True, type=float)
    p.add_argument("--max-drift-ms", required=True, type=float)
    p.add_argument("--max-duration-delta-ms", required=True, type=float)
    a = p.parse_args(argv)
    code, result = review(a.root, a.reference, a.candidate, a.times, a.window_ms,
                          a.max_lag_ms, a.min_correlation, a.max_drift_ms,
                          a.max_duration_delta_ms)
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
    return code


if __name__ == "__main__":
    sys.exit(main())
