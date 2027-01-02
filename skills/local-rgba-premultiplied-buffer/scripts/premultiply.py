"""Convert explicitly declared straight-alpha 8-bit RGBA to an encoded-channel raw buffer."""
import argparse
import hashlib
import io
import json
import os
import re
import stat
import struct
import sys
from PIL import Image

NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,95}\.png", re.ASCII)
MAX = 4 * 1024 * 1024
COLOR_KEYS = {"icc_profile", "gamma", "chromaticity", "srgb"}


def read_source(root, name):
    if not NAME.fullmatch(name):
        raise ValueError("PNG basename required")
    rootfd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=rootfd)
        try:
            before = os.fstat(fd)
            if not stat.S_ISREG(before.st_mode) or not 33 <= before.st_size <= MAX:
                raise ValueError("input type/size")
            with os.fdopen(fd, "rb", closefd=False) as source:
                raw = source.read(MAX + 1)
            after = os.fstat(fd)
            if len(raw) != before.st_size or after.st_size != before.st_size or after.st_mtime_ns != before.st_mtime_ns:
                raise ValueError("input changed")
            return raw
        finally:
            os.close(fd)
    finally:
        os.close(rootfd)


def decode(raw):
    if not 33 <= len(raw) <= MAX or raw[:16] != b"\x89PNG\r\n\x1a\n\x00\x00\x00\x0dIHDR":
        raise ValueError("invalid PNG header")
    w, h, depth, color = struct.unpack(">IIBB", raw[16:26])
    if not (1 <= w <= 1024 and 1 <= h <= 1024 and depth == 8 and color == 6):
        raise ValueError("8-bit RGBA PNG required")
    with Image.open(io.BytesIO(raw), formats=("PNG",)) as im:
        if im.mode != "RGBA" or im.size != (w, h) or im.n_frames != 1 or getattr(im, "is_animated", False) or COLOR_KEYS.intersection(im.info):
            raise ValueError("unsupported PNG")
        im.verify()
    with Image.open(io.BytesIO(raw), formats=("PNG",)) as im:
        im.load()
        pixels = im.tobytes()
    if len(pixels) != w*h*4:
        raise ValueError("decoded size mismatch")
    return w, h, pixels


def premultiply(raw):
    w, h, src = decode(raw)
    output = bytearray(src)
    for i in range(0, len(output), 4):
        a = src[i + 3]
        for j in range(3):
            output[i+j] = (src[i+j]*a + 127)//255
    # Verify exact alpha preservation, integer rounding residual, and any opaque pixels.
    for i in range(0, len(output), 4):
        a = src[i + 3]
        if output[i+3] != a or any(output[i+j] > a or abs(output[i+j]*255-src[i+j]*a) > 127 for j in range(3)):
            raise ValueError("output verification failed")
        if a == 255 and output[i:i+4] != src[i:i+4]:
            raise ValueError("opaque pixel mismatch")
    result = bytes(output)
    receipt = {"ok": True, "width": w, "height": h, "stride_bytes": w*4,
               "byte_count": len(result), "format": "raw_RGBA8_row_major_top_left",
               "alpha": "premultiplied", "arithmetic": "encoded_channel_integer_not_linear_light",
               "source_sha256": hashlib.sha256(raw).hexdigest(),
               "output_sha256": hashlib.sha256(result).hexdigest()}
    return result, receipt


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True)
    parser.add_argument("--image", required=True)
    parser.add_argument("--input-alpha", required=True, choices=("straight",))
    parser.add_argument("--arithmetic", required=True, choices=("encoded-channel",))
    args = parser.parse_args()
    try:
        output, receipt = premultiply(read_source(args.root, args.image))
    except (ValueError, TypeError, OSError, EOFError, Image.DecompressionBombError, struct.error):
        print('{"ok":false,"reason":"invalid_or_unsupported_input"}', file=sys.stderr)
        return 2
    print(json.dumps(receipt), file=sys.stderr)
    sys.stdout.buffer.write(output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
