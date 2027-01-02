"""Measure sample-step and slope changes around an explicitly planned PCM splice."""
import argparse
import io
import json
import os
import re
import stat
import struct
import sys
import wave

MAX = 24 * 1024 * 1024
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,95}\.wav", re.ASCII)


def read_clip(rootfd, name):
    if not NAME.fullmatch(name):
        raise ValueError("WAV basename required")
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=rootfd)
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or not 44 <= before.st_size <= MAX:
            raise ValueError("input size/type")
        with os.fdopen(fd, "rb", closefd=False) as source:
            raw = source.read(MAX + 1)
        after = os.fstat(fd)
        if len(raw) != before.st_size or after.st_size != before.st_size or after.st_mtime_ns != before.st_mtime_ns:
            raise ValueError("input changed")
    finally:
        os.close(fd)
    return decode(raw)


def decode(raw):
    with wave.open(io.BytesIO(raw), "rb") as source:
        rate, channels, count = source.getframerate(), source.getnchannels(), source.getnframes()
        if not (8000 <= rate <= 48000 and channels in (1, 2) and source.getsampwidth() == 2 and source.getcomptype() == "NONE" and 2 <= count <= rate * 120):
            raise ValueError("unsupported PCM")
        data = source.readframes(count)
    if len(data) != count * channels * 2:
        raise ValueError("truncated PCM")
    return rate, channels, count, data


def frame(clip, index):
    return struct.unpack_from("<" + "h" * clip[1], clip[3], index * clip[1] * 2)


def metrics(lprev, last, first, rnext):
    details = []
    for u, v, x, y in zip(lprev, last, first, rnext):
        before, step, after = v - u, x - v, y - x
        details.append({"left_last": v, "right_first": x, "join_step": step,
                        "left_step": before, "right_step": after,
                        "slope_change": max(abs(step - before), abs(after - step))})
    return max(abs(d["join_step"]) for d in details), max(d["slope_change"] for d in details), details


def examine(left, right, lcut, rcut, radius, limit):
    if left[:2] != right[:2]:
        raise ValueError("incompatible clips")
    if any(type(n) is not int for n in (lcut, rcut, radius, limit)):
        raise ValueError("integer parameters required")
    if not 2 <= lcut <= left[2] or not 0 <= rcut <= right[2] - 2 or not 0 <= radius <= 128 or not 1 <= limit <= 10:
        raise ValueError("parameter bounds")
    ls = range(max(2, lcut - radius), min(left[2], lcut + radius) + 1)
    rs = range(max(0, rcut - radius), min(right[2] - 2, rcut + radius) + 1)
    lframes = {i: (frame(left, i - 2), frame(left, i - 1)) for i in ls}
    rframes = {i: (frame(right, i), frame(right, i + 1)) for i in rs}
    def actual(i, j):
        peak, slope, rows = metrics(*lframes[i], *rframes[j])
        return {"left_end_exclusive": i, "right_start_inclusive": j,
                "left_offset": i-lcut, "right_offset": j-rcut,
                "worst_abs_join_step": peak, "worst_slope_change": slope,
                "channels": rows}
    # Rank by worst-channel join step, slope mismatch, total movement, then coordinates.
    # Store only ranked integer keys until the selected reports are requested.
    ranks = []
    for i in ls:
        for j in rs:
            peak, slope, _ = metrics(*lframes[i], *rframes[j])
            ranks.append((peak, slope, abs(i-lcut)+abs(j-rcut), i, j))
    ranks.sort()
    return {"ok": True, "sample_rate": left[0], "channels": left[1],
            "requested": actual(lcut, rcut), "evaluated_pairs": len(ranks),
            "candidates": [actual(i, j) for _, _, _, i, j in ranks[:limit]],
            "review_only": True}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True)
    parser.add_argument("--left", required=True)
    parser.add_argument("--right", required=True)
    parser.add_argument("--left-end", required=True, type=int)
    parser.add_argument("--right-start", required=True, type=int)
    parser.add_argument("--radius", required=True, type=int)
    parser.add_argument("--limit", type=int, default=5)
    x = parser.parse_args()
    try:
        rootfd = os.open(x.root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            left, right = read_clip(rootfd, x.left), read_clip(rootfd, x.right)
        finally:
            os.close(rootfd)
        result = examine(left, right, x.left_end, x.right_start, x.radius, x.limit)
    except (ValueError, TypeError, OSError, EOFError, wave.Error, OverflowError):
        print('{"ok":false,"reason":"invalid_or_incompatible_input"}')
        return 2
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
