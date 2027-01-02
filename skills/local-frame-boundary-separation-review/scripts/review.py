import argparse
import io
import json
import math
import os
import re
import stat
import statistics
import struct
import sys

from PIL import Image

MAX = 8 * 1024 * 1024
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,95}\.png", re.ASCII)
COLOR = {"icc_profile", "gamma", "chromaticity", "srgb"}


def unique(pairs):
    d = {}
    for k, v in pairs:
        if k in d:
            raise ValueError("duplicate key")
        d[k] = v
    return d


def read(root, name):
    if type(name) is not str or not NAME.fullmatch(name):
        raise ValueError("PNG basename required")
    rootfd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=rootfd)
        try:
            before = os.fstat(fd)
            if not stat.S_ISREG(before.st_mode) or not 33 <= before.st_size <= MAX:
                raise ValueError("file size/type")
            with os.fdopen(fd, "rb", closefd=False) as f:
                raw = f.read(MAX + 1)
            after = os.fstat(fd)
            if len(raw) != before.st_size or after.st_size != before.st_size or after.st_mtime_ns != before.st_mtime_ns:
                raise ValueError("changed file")
            return raw
        finally:
            os.close(fd)
    finally:
        os.close(rootfd)


def decode(raw):
    if not 33 <= len(raw) <= MAX or raw[:16] != b"\x89PNG\r\n\x1a\n\x00\x00\x00\x0dIHDR":
        raise ValueError("PNG header")
    w, h, depth, color = struct.unpack(">IIBB", raw[16:26])
    if not (1 <= w <= 2048 and 1 <= h <= 2048 and depth == 8 and color == 2):
        raise ValueError("native RGB8 required")
    with Image.open(io.BytesIO(raw), formats=("PNG",)) as im:
        if im.mode != "RGB" or im.size != (w, h) or im.n_frames != 1 or COLOR.intersection(im.info) or "transparency" in im.info:
            raise ValueError("unsupported PNG")
        im.verify()
    with Image.open(io.BytesIO(raw), formats=("PNG",)) as im:
        im.load()
        return im.copy()


def number(v, a, b):
    if type(v) not in (int, float) or not math.isfinite(v) or not a <= v <= b:
        raise ValueError("number")
    return float(v)


def point(v, w, h):
    if type(v) is not list or len(v) != 2 or any(type(n) is not int for n in v) or not (0 <= v[0] < w and 0 <= v[1] < h):
        raise ValueError("point")
    return tuple(v)


def luminance(p):
    def linear(v):
        x = v / 255.0
        return x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055)**2.4
    return sum(k * linear(v) for k, v in zip((0.2126, 0.7152, 0.0722), p))


def review(root, raw):
    if not 0 < len(raw) <= 65536:
        raise ValueError("manifest size")
    d = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
    if type(d) is not dict or set(d) != {"image", "pairs", "max_distance_px", "min_ratio"}:
        raise ValueError("fields")
    pairs = d["pairs"]
    dist, threshold = number(d["max_distance_px"], 1, 64), number(d["min_ratio"], 1, 21)
    if type(pairs) is not list or not 5 <= len(pairs) <= 200:
        raise ValueError("pair count")
    im = decode(read(root, d["image"]))
    w, h = im.size
    checked, seen, missing = [], set(), 0
    for pair in pairs:
        if pair is None:
            missing += 1
            continue
        if type(pair) is not list or len(pair) != 2:
            raise ValueError("pair")
        a, b = (point(p, w, h) for p in pair)
        if a == b or math.dist(a, b) > dist or tuple(sorted((a, b))) in seen:
            raise ValueError("pair distance or duplicate")
        seen.add(tuple(sorted((a, b))))
        checked.append((a, b))
    if missing:
        return {"status": "UNKNOWN", "reason": "missing_pair_evidence", "missing_pairs": missing,
                "visual_approval": False}
    values = []
    for a, b in checked:
        p, q = sorted((luminance(im.getpixel(a)), luminance(im.getpixel(b))))
        values.append((q + 0.05) / (p + 0.05))
    flagged = sum(v < threshold for v in values)
    return {"status": "REVIEW_LOW_SEPARATION" if flagged else "MEASURED_PAIRS_AT_OR_ABOVE_THRESHOLD",
            "minimum_ratio": min(values), "median_ratio": statistics.median(values),
            "below_threshold_pairs": flagged, "pair_count": len(values), "ratios": values,
            "visual_approval": False}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True)
    args = parser.parse_args()
    try:
        out = review(args.root, sys.stdin.buffer.read(65537))
    except (ValueError, TypeError, OverflowError, UnicodeError, RecursionError, OSError, EOFError,
            Image.DecompressionBombError, struct.error):
        print('{"status":"INVALID_INPUT","visual_approval":false}')
        return 2
    print(json.dumps(out))
    return 1 if out["status"] == "UNKNOWN" else 0


if __name__ == "__main__":
    sys.exit(main())
