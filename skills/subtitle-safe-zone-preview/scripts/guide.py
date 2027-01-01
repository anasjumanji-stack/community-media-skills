"""Local transparent geometry guide from an explicitly authorized PNG canvas."""
import io
import json
import os
import re
import stat
import sys

MAX_INPUT = 16_384
MAX_FILE = 16 * 1024 * 1024
MAX_PIXELS = 4_000_000
MAX_BLOCKS = 100
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
SAFE_COLOR = (40, 220, 90, 255)
INSIDE_COLOR = (70, 140, 255, 255)
OUTSIDE_COLOR = (255, 65, 45, 255)


def unique_keys(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("duplicate key")
        result[key] = value
    return result


def exact(obj, fields):
    if not isinstance(obj, dict) or set(obj) != fields:
        raise ValueError("unexpected fields")


def local_path(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_./-]{1,200}", value) or value.startswith("/"):
        raise ValueError("explicit relative base path required")
    parts = value.split("/")
    if any(not p or p.startswith(".") or ".." in p for p in parts) or not parts[-1].lower().endswith(".png"):
        raise ValueError("unsafe or non-PNG path")
    return parts


def read_png(path):
    parts = local_path(path)
    if any(not hasattr(os, k) for k in ("O_DIRECTORY", "O_NOFOLLOW", "O_NONBLOCK")) or os.open not in os.supports_dir_fd:
        raise ValueError("safe file access unavailable")
    directory = os.open(".", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        for part in parts[:-1]:
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=directory)
            os.close(directory)
            directory = child
        fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        try:
            before = os.fstat(fd)
            if not stat.S_ISREG(before.st_mode) or not 8 <= before.st_size <= MAX_FILE:
                raise ValueError("invalid bounded regular PNG")
            with os.fdopen(fd, "rb", closefd=False) as fp:
                data = fp.read(MAX_FILE+1)
            after = os.fstat(fd)
            if len(data) != before.st_size or (after.st_size,after.st_mtime_ns,after.st_ctime_ns) != (
                    before.st_size,before.st_mtime_ns,before.st_ctime_ns):
                raise ValueError("PNG changed during read")
            if not data.startswith(PNG_SIGNATURE):
                raise ValueError("not PNG data")
            return data
        finally:
            os.close(fd)
    finally:
        os.close(directory)


def integer(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError("invalid bounded integer")
    return value


def rect(value, block=False):
    keys = {"x", "y", "width", "height"} | ({"id"} if block else set())
    exact(value, keys)
    if block and (not isinstance(value["id"], str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}",value["id"])):
        raise ValueError("invalid block label")
    return (integer(value["x"],0,MAX_PIXELS), integer(value["y"],0,MAX_PIXELS),
            integer(value["width"],1,MAX_PIXELS), integer(value["height"],1,MAX_PIXELS))


def validate(doc):
    exact(doc, {"base","safe","blocks","stroke_px"})
    local_path(doc["base"])
    rect(doc["safe"])
    integer(doc["stroke_px"],1,12)
    blocks = doc["blocks"]
    if not isinstance(blocks,list) or len(blocks)>MAX_BLOCKS:
        raise ValueError("invalid block count")
    ids=set()
    for block in blocks:
        rect(block,True)
        if block["id"] in ids:
            raise ValueError("duplicate block ID")
        ids.add(block["id"])
    return doc


def parse(raw):
    if len(raw)>MAX_INPUT:
        raise ValueError("input exceeds limit")
    try:
        return validate(json.loads(raw,object_pairs_hook=unique_keys))
    except (RecursionError,OverflowError):
        raise ValueError("invalid input") from None


def pillow_support():
    try:
        from PIL import Image,ImageDraw
    except ImportError:
        raise ValueError("existing Pillow unavailable") from None
    return Image,ImageDraw


def canvas_size(data,Image):
    try:
        with Image.open(io.BytesIO(data),formats=["PNG"]) as im:
            if im.format != "PNG" or im.width*im.height>MAX_PIXELS or min(im.size)<1:
                raise ValueError("invalid image dimensions")
            if getattr(im,"n_frames",1)!=1 or im.getexif().get(274,1)!=1:
                raise ValueError("requires static upright PNG")
            im.load()
            return im.size
    except Image.DecompressionBombError:
        raise ValueError("PNG pixel limit exceeded") from None


def contained(inner,outer):
    x,y,w,h=inner
    a,b,c,d=outer
    return x>=a and y>=b and x+w<=a+c and y+h<=b+d


def intersects(a,b):
    x,y,w,h=a
    i,j,k,l=b
    return max(x,i)<min(x+w,i+k) and max(y,j)<min(y+h,j+l)


def outline(draw,r,color,stroke):
    x,y,w,h=r
    draw.rectangle((x,y,x+w-1,y+h-1), outline=color,width=min(stroke,w,h))


def render(doc):
    validate(doc)
    Image,ImageDraw=pillow_support()
    width,height=canvas_size(read_png(doc["base"]),Image)
    canvas=(0,0,width,height)
    safe=rect(doc["safe"])
    blocks=[rect(b,True) for b in doc["blocks"]]
    if not contained(safe,canvas) or any(not contained(r,canvas) for r in blocks):
        raise ValueError("rectangle outside canvas")
    outside=sum(not contained(r,safe) for r in blocks)
    collisions=sum(intersects(a,b) for i,a in enumerate(blocks) for b in blocks[i+1:])
    guide=Image.new("RGBA",(width,height))
    draw=ImageDraw.Draw(guide)
    stroke=doc["stroke_px"]
    outline(draw,safe,SAFE_COLOR,stroke)
    # Outside blocks drawn last so their warning remains on intersecting edges.
    for r in sorted(blocks,key=lambda r:not contained(r,safe)):
        outline(draw,r,INSIDE_COLOR if contained(r,safe) else OUTSIDE_COLOR,stroke)
    out=io.BytesIO()
    guide.save(out,format="PNG")
    return out.getvalue(),dict(canvas_width=width,canvas_height=height,
                              blocks=len(blocks),blocks_outside_safe=outside,intersecting_block_pairs=collisions,
                              final_video_verified=False)


def main():
    try:
        png,result=render(parse(sys.stdin.buffer.read(MAX_INPUT+1)))
    except (ValueError,OSError,UnicodeError,SyntaxError):
        print("Guide unavailable; verify authorized PNG, bounds and explicit geometry.",file=sys.stderr)
        return 2
    sys.stdout.buffer.write(png)
    print(json.dumps(result,allow_nan=False),file=sys.stderr)
    return 0


if __name__=="__main__":
    sys.exit(main())
