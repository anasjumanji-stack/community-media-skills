"""Read two authorized local PNGs, emit a bounded RGBA placement preview."""
import io
import json
import os
import re
import stat
import sys

MAX_INPUT = 8192
MAX_FILE = 16 * 1024 * 1024
MAX_PIXELS = 4_000_000
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


def unique_keys(entries):
    result = {}
    for key, value in entries:
        if key in result:
            raise ValueError("duplicate key")
        result[key] = value
    return result


def local_path(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_./-]{1,200}", value) or value.startswith("/"):
        raise ValueError("explicit relative PNG path required")
    parts = value.split("/")
    if any(not p or p.startswith(".") or ".." in p for p in parts) or not parts[-1].lower().endswith(".png"):
        raise ValueError("unsafe or non-PNG path")
    return parts


def read_png(path):
    parts = local_path(path)
    if any(not hasattr(os, x) for x in ("O_DIRECTORY", "O_NOFOLLOW", "O_NONBLOCK")) or os.open not in os.supports_dir_fd:
        raise ValueError("safe file access unavailable")
    directory = os.open(".", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        for component in parts[:-1]:
            child = os.open(component, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=directory)
            os.close(directory)
            directory = child
        fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        try:
            before = os.fstat(fd)
            if not stat.S_ISREG(before.st_mode) or not 8 <= before.st_size <= MAX_FILE:
                raise ValueError("PNG must be a bounded regular file")
            with os.fdopen(fd, "rb", closefd=False) as fp:
                content = fp.read(MAX_FILE+1)
            after = os.fstat(fd)
            fingerprint = lambda s: (s.st_size,s.st_mtime_ns,s.st_ctime_ns)
            if len(content) != before.st_size or fingerprint(after) != fingerprint(before):
                raise ValueError("PNG changed while reading")
            if not content.startswith(PNG_MAGIC):
                raise ValueError("not PNG bytes")
            return content, (before.st_dev, before.st_ino)
        finally:
            os.close(fd)
    finally:
        os.close(directory)


def validate(doc):
    if not isinstance(doc, dict) or set(doc) != {"base", "overlay", "x", "y"}:
        raise ValueError("unexpected or missing fields")
    local_path(doc["base"])
    local_path(doc["overlay"])
    if doc["base"] == doc["overlay"]:
        raise ValueError("inputs must be distinct")
    for key in ("x", "y"):
        if type(doc[key]) is not int or not 0 <= doc[key] <= MAX_PIXELS:
            raise ValueError("invalid coordinates")
    return doc


def parse(raw):
    if len(raw) > MAX_INPUT:
        raise ValueError("input exceeds limit")
    try:
        return validate(json.loads(raw, object_pairs_hook=unique_keys))
    except (RecursionError, OverflowError):
        raise ValueError("invalid input") from None


def pillow_image():
    try:
        from PIL import Image
    except ImportError:
        raise ValueError("existing Pillow unavailable") from None
    return Image


def decode(raw, *, overlay, Image):
    with Image.open(io.BytesIO(raw), formats=["PNG"]) as image:
        if image.format != "PNG" or image.width*image.height > MAX_PIXELS or min(image.size) < 1:
            raise ValueError("PNG dimensions or format invalid")
        if getattr(image, "n_frames", 1) != 1:
            raise ValueError("animated PNG unsupported")
        if image.getexif().get(274, 1) != 1:
            raise ValueError("PNG orientation must be upright")
        if image.mode not in (("RGBA",) if overlay else ("RGB","RGBA")):
            raise ValueError("unsupported channel mode")
        if image.mode == "RGB" and "transparency" in image.info:
            raise ValueError("RGB transparency key unsupported")
        metadata = {key: image.info.get(key) for key in ("icc_profile", "gamma", "srgb", "chromaticity")}
        image.load()
        # Copy only channel values to an empty image to avoid ancillary data carryover.
        copy = Image.frombytes("RGBA", image.size, image.convert("RGBA").tobytes())
        return copy, metadata


def composite(doc):
    validate(doc)
    Image = pillow_image()
    base_data, base_id = read_png(doc["base"])
    overlay_data, overlay_id = read_png(doc["overlay"])
    if base_id == overlay_id:
        raise ValueError("inputs refer to same file")
    try:
        base, base_meta = decode(base_data, overlay=False, Image=Image)
        overlay, over_meta = decode(overlay_data, overlay=True, Image=Image)
    except Image.DecompressionBombError:
        raise ValueError("PNG pixel limit exceeded") from None
    # If only one image declares a color characteristic, it is not established
    # that their encoded channels share the same color space.
    if base_meta != over_meta:
        raise ValueError("different explicit color metadata")
    low, high = overlay.getchannel("A").getextrema()
    if low == 255 or high == 0:
        raise ValueError("overlay needs both transparency and visible alpha")
    x, y = doc["x"], doc["y"]
    if x+overlay.width > base.width or y+overlay.height > base.height:
        raise ValueError("overlay outside full base bounds")
    base.alpha_composite(overlay, (x,y))
    out = io.BytesIO()
    base.save(out, format="PNG")
    return out.getvalue()


def main():
    try:
        png = composite(parse(sys.stdin.buffer.read(MAX_INPUT+1)))
    except (ValueError, OSError, UnicodeError, SyntaxError):
        print("Composite preview unavailable; check authorized PNGs, channels, dimensions, metadata and placement.", file=sys.stderr)
        return 2
    sys.stdout.buffer.write(png)
    print("Rendered PNG placement preview; inspect final composition visually.", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
