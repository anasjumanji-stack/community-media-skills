"""Bounded local straight-alpha preview using two explicit opaque backgrounds."""
import argparse,io,json,os,re,stat,sys
from PIL import Image
MAX_BYTES=4*1024*1024
NAME=re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,95}\.png',re.ASCII)
def color(s):
    if type(s) is not str or not re.fullmatch(r'[0-9A-Fa-f]{6}',s):raise ValueError("explicit RRGGBB required")
    return tuple(int(s[i:i+2],16) for i in (0,2,4))
def read_local(root,name):
    if type(name) is not str or not NAME.fullmatch(name):raise ValueError("PNG basename required")
    d=os.open(root,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        f=os.open(name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=d)
        try:
            before=os.fstat(f)
            if not stat.S_ISREG(before.st_mode) or not 1<=before.st_size<=MAX_BYTES:raise ValueError("input type or size")
            with os.fdopen(f,'rb',closefd=False) as src:raw=src.read(MAX_BYTES+1)
            after=os.fstat(f)
            if len(raw)!=before.st_size or after.st_size!=before.st_size or after.st_mtime_ns!=before.st_mtime_ns:raise ValueError("changed input")
            return raw
        finally:os.close(f)
    finally:os.close(d)
def preview(raw,a,b):
    ca,cb=color(a),color(b)
    if ca==cb:raise ValueError("two distinct backgrounds required")
    if not 1<=len(raw)<=MAX_BYTES:raise ValueError("PNG byte bounds")
    with Image.open(io.BytesIO(raw),formats=['PNG']) as im:
        w,h=im.size
        if not (1<=w<=1024 and 1<=h<=1024) or im.mode!='RGBA' or getattr(im,'n_frames',1)!=1:raise ValueError("strict bounded single RGBA PNG required")
        if any(k in im.info for k in ('icc_profile','gamma','srgb','chromaticity')):raise ValueError("color-managed asset is outside this subset")
        im.load()
        result=Image.new('RGB',(2*w,h))
        for x,c in ((0,ca),(w,cb)):
            opaque=Image.new('RGBA',(w,h),(*c,255))
            result.paste(Image.alpha_composite(opaque,im).convert('RGB'),(x,0))
        out=io.BytesIO();result.save(out,format='PNG',compress_level=6)
    return out.getvalue()
def main():
    p=argparse.ArgumentParser();p.add_argument('--root',required=True);p.add_argument('--image',required=True);p.add_argument('--background-a',required=True);p.add_argument('--background-b',required=True);a=p.parse_args()
    try:result=preview(read_local(a.root,a.image),a.background_a,a.background_b)
    except (ValueError,OSError,Image.DecompressionBombError,OverflowError,TypeError):
        print(json.dumps({'ok':False,'reason':'invalid_or_unsupported_image'}),file=sys.stderr);return 2
    sys.stdout.buffer.write(result);return 0
if __name__=='__main__':sys.exit(main())
