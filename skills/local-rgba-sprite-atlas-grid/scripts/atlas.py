"""Assemble an exact native RGBA tile grid with transparent gutters."""
import argparse
import hashlib
import io
import json
import os
import re
import stat
import sys
from PIL import Image

NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,95}\.png", re.ASCII)
MAX_FILE = 4 * 1024 * 1024
MAX_TOTAL = 32 * 1024 * 1024
MAX_MANIFEST = 32768
COLOR_KEYS = {"icc_profile", "gamma", "chromaticity", "srgb"}


def unique(pairs):
    obj = {}
    for k, v in pairs:
        if k in obj:
            raise ValueError("duplicate key")
        obj[k] = v
    return obj


def integer(value, lo, hi):
    if type(value) is not int or not lo <= value <= hi:
        raise ValueError("invalid parameter")
    return value


def parse(raw):
    if not 0 < len(raw) <= MAX_MANIFEST:
        raise ValueError("manifest size")
    obj = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
    if type(obj) is not dict or set(obj) != {"tiles", "tile_width", "tile_height", "columns", "gutter"}:
        raise ValueError("fields")
    tiles = obj["tiles"]
    if type(tiles) is not list or not 1 <= len(tiles) <= 64:
        raise ValueError("tile count")
    if any(type(n) is not str or not NAME.fullmatch(n) for n in tiles) or len(set(tiles)) != len(tiles):
        raise ValueError("distinct PNG basename required")
    tw, th = integer(obj["tile_width"], 1, 1024), integer(obj["tile_height"], 1, 1024)
    cols = integer(obj["columns"], 1, len(tiles))
    gap = integer(obj["gutter"], 0, 32)
    rows = (len(tiles) + cols - 1) // cols
    w, h = cols * tw + (cols + 1) * gap, rows * th + (rows + 1) * gap
    if not 1 <= w <= 2048 or not 1 <= h <= 2048:
        raise ValueError("atlas dimensions")
    return tiles, tw, th, cols, gap, w, h


def read_raw(rootfd, name, remaining):
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=rootfd)
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or not 8 <= before.st_size <= min(MAX_FILE, remaining):
            raise ValueError("input type/size")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read(min(MAX_FILE, remaining) + 1)
        after = os.fstat(fd)
        if len(raw) != before.st_size or after.st_size != before.st_size or after.st_mtime_ns != before.st_mtime_ns:
            raise ValueError("input changed")
        return raw
    finally:
        os.close(fd)


def load_tile(raw, size):
    with Image.open(io.BytesIO(raw), formats=("PNG",)) as im:
        if im.mode != "RGBA" or im.size != size or im.n_frames != 1 or getattr(im, "is_animated", False) or COLOR_KEYS.intersection(im.info):
            raise ValueError("unsupported tile")
        im.verify()
    with Image.open(io.BytesIO(raw), formats=("PNG",)) as im:
        im.load()
        return im.copy()


def assemble(root, manifest):
    tiles, tw, th, cols, gap, w, h = parse(manifest)
    sheet = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    records = []
    expected = []
    remaining = MAX_TOTAL
    rootfd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        for i, name in enumerate(tiles):
            raw = read_raw(rootfd, name, remaining)
            remaining -= len(raw)
            tile = load_tile(raw, (tw, th))
            x, y = gap + (i % cols) * (tw + gap), gap + (i // cols) * (th + gap)
            sheet.paste(tile, (x, y))  # no alpha mask: preserve all RGBA, including hidden RGB
            rect = (x, y, x + tw, y + th)
            expected.append((rect, tile.tobytes()))
            records.append({"name": name, "rect": list(rect), "source_sha256": hashlib.sha256(raw).hexdigest()})
    finally:
        os.close(rootfd)
    stream = io.BytesIO()
    sheet.save(stream, "PNG")
    output = stream.getvalue()
    with Image.open(io.BytesIO(output), formats=("PNG",)) as decoded:
        decoded.load()
        if decoded.mode != "RGBA" or decoded.size != (w, h) or decoded.tobytes() != sheet.tobytes():
            raise ValueError("output mismatch")
        for rect, data in expected:
            if decoded.crop(rect).tobytes() != data:
                raise ValueError("tile mismatch")
    return output, {"ok": True, "size": [w, h], "gutter": gap,
                    "rect_convention": "left_top_inclusive_right_bottom_exclusive",
                    "tiles": records, "output_sha256": hashlib.sha256(output).hexdigest()}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--root", required=True)
    args = p.parse_args()
    try:
        output, receipt = assemble(args.root, sys.stdin.buffer.read(MAX_MANIFEST + 1))
    except (ValueError, OSError, UnicodeError, EOFError, TypeError, RecursionError, Image.DecompressionBombError):
        print('{"ok":false,"reason":"invalid_input_or_unsupported_tile"}', file=sys.stderr)
        return 2
    print(json.dumps(receipt), file=sys.stderr)
    sys.stdout.buffer.write(output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
