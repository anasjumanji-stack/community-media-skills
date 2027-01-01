"""Create a bounded local RTL transparent PNG; never downloads or writes files."""
import io
import json
import os
import re
import stat
import sys
import unicodedata

MAX_INPUT = 16_384
MAX_FONT = 16 * 1024 * 1024
FIELDS = {"font", "lines", "width", "height", "margin_px", "line_gap_px",
          "min_font_px", "max_font_px", "color"}


def unique_keys(items):
    out = {}
    for k, v in items:
        if k in out:
            raise ValueError("duplicate JSON key")
        out[k] = v
    return out


def integer(value, lo, hi):
    if type(value) is not int or not lo <= value <= hi:
        raise ValueError("integer outside allowed bounds")
    return value


def font_path(path):
    if not isinstance(path, str) or not re.fullmatch(r"[A-Za-z0-9_./-]{1,200}", path) or path.startswith("/"):
        raise ValueError("font must be explicit relative path")
    parts = path.split("/")
    if any(not p or p.startswith(".") or ".." in p for p in parts):
        raise ValueError("unsafe font path")
    if not parts[-1].lower().endswith((".ttf", ".otf")):
        raise ValueError("font must be TTF or OTF")
    return parts


def load_font_file(path):
    parts = font_path(path)
    required = ("O_DIRECTORY", "O_NOFOLLOW", "O_NONBLOCK")
    if any(not hasattr(os, name) for name in required) or os.open not in os.supports_dir_fd:
        raise ValueError("safe relative file access unavailable")
    directory = os.open(".", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        for part in parts[:-1]:
            next_dir = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=directory)
            os.close(directory)
            directory = next_dir
        fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        try:
            before = os.fstat(fd)
            if not stat.S_ISREG(before.st_mode) or not 4 <= before.st_size <= MAX_FONT:
                raise ValueError("font is not a bounded regular file")
            with os.fdopen(fd, "rb", closefd=False) as stream:
                data = stream.read(MAX_FONT+1)
            after = os.fstat(fd)
            if (after.st_size, after.st_mtime_ns, after.st_ctime_ns) != (
                    before.st_size, before.st_mtime_ns, before.st_ctime_ns) or len(data) != before.st_size:
                raise ValueError("font changed while reading")
            if data[:4] not in (b"\x00\x01\x00\x00", b"OTTO"):
                raise ValueError("unsupported font signature")
            return data
        finally:
            os.close(fd)
    finally:
        os.close(directory)


def arabic_letter(c):
    cp = ord(c)
    return (0x0600 <= cp <= 0x06ff or 0x0750 <= cp <= 0x077f or 0x08a0 <= cp <= 0x08ff) and unicodedata.category(c).startswith("L")


def validate(data):
    if not isinstance(data, dict) or set(data) != FIELDS:
        raise ValueError("unexpected or missing field")
    font_path(data["font"])
    lines = data["lines"]
    if not isinstance(lines, list) or not 1 <= len(lines) <= 8:
        raise ValueError("invalid line count")
    total = 0
    for line in lines:
        if not isinstance(line, str) or not 1 <= len(line) <= 140 or not line.strip():
            raise ValueError("invalid line")
        if any(unicodedata.category(c).startswith("C") or unicodedata.category(c) in ("Zl", "Zp") for c in line):
            raise ValueError("control or formatting character in line")
        if not any(arabic_letter(c) for c in line):
            raise ValueError("line must have Arabic-script letter")
        total += len(line)
    if total > 480:
        raise ValueError("text exceeds total limit")
    w, h = integer(data["width"], 32, 4096), integer(data["height"], 32, 4096)
    if w*h > 4_000_000:
        raise ValueError("canvas exceeds limit")
    margin = integer(data["margin_px"], 1, 512)
    if 2*margin >= min(w,h):
        raise ValueError("margin exceeds canvas")
    integer(data["line_gap_px"], 0, 128)
    minimum = integer(data["min_font_px"], 6, 144)
    integer(data["max_font_px"], minimum, 144)
    color = data["color"]
    if not isinstance(color, str) or not re.fullmatch(r"#[0-9A-Fa-f]{8}", color) or color[-2:] == "00":
        raise ValueError("RGBA hex with nonzero alpha required")
    return data


def parse(raw):
    if len(raw) > MAX_INPUT:
        raise ValueError("input exceeds limit")
    try:
        return validate(json.loads(raw, object_pairs_hook=unique_keys))
    except (RecursionError, OverflowError):
        raise ValueError("invalid input") from None


def pillow_support():
    try:
        from PIL import Image, ImageDraw, ImageFont, features
    except ImportError:
        raise ValueError("Pillow unavailable; requires existing Pillow with RAQM") from None
    if not features.check("raqm") or not hasattr(ImageFont, "Layout") or not hasattr(ImageFont.Layout, "RAQM"):
        raise ValueError("RAQM shaping unavailable")
    return Image, ImageDraw, ImageFont


def render(data):
    data = validate(data)
    Image, ImageDraw, ImageFont = pillow_support()
    raw_font = load_font_file(data["font"])
    w, h, margin = data["width"], data["height"], data["margin_px"]
    image = Image.new("RGBA", (w,h))
    draw = ImageDraw.Draw(image)
    layout = dict(direction="rtl", language="ar")
    lines = data["lines"]
    gap = data["line_gap_px"]
    best = None
    for size in range(data["max_font_px"], data["min_font_px"] - 1, -1):
        font = ImageFont.truetype(io.BytesIO(raw_font), size=size, layout_engine=ImageFont.Layout.RAQM)
        boxes = [draw.textbbox((0,0), line, font=font, **layout) for line in lines]
        widths, heights = [r-l for l,t,r,b in boxes], [b-t for l,t,r,b in boxes]
        total = sum(heights) + gap * (len(lines)-1)
        if min(widths) > 0 and min(heights) > 0 and max(widths) <= w-2*margin and total <= h-2*margin:
            best = size, font, boxes, total
            break
    if best is None:
        raise ValueError("no font size fits required margin")
    size, font, boxes, total = best
    color = tuple(int(data["color"][i:i+2],16) for i in (1,3,5,7))
    top = (h-total)//2
    for line, (l,t,r,b) in zip(lines, boxes):
        draw.text((w-margin-r, top-t), line, font=font, fill=color, **layout)
        top += b-t+gap
    alpha_bounds = image.getchannel("A").getbbox()
    if alpha_bounds is None:
        raise ValueError("no rendered content")
    l,t,r,b = alpha_bounds
    if l < margin or t < margin or r > w-margin or b > h-margin:
        raise ValueError("rendered alpha exceeds requested margin")
    png = io.BytesIO()
    image.save(png, format="PNG")
    return png.getvalue(), size


def main():
    try:
        png, size = render(parse(sys.stdin.buffer.read(MAX_INPUT + 1)))
    except (ValueError, OSError, UnicodeError):
        print("RTL preview unavailable; check approved font path, RAQM, input and fit.", file=sys.stderr)
        return 2
    sys.stdout.buffer.write(png)
    print(f"Rendered RTL preview at {size}px; review glyphs and final composite.", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
