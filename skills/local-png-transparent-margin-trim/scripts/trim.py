"""Lossless bounded removal of solely zero-alpha PNG padding."""
import argparse,hashlib,io,json,os,re,stat,sys
from PIL import Image
MAX_BYTES=4*1024*1024
NAME=re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,95}\.png',re.ASCII)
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
            if len(raw)!=before.st_size or after.st_size!=before.st_size or after.st_mtime_ns!=before.st_mtime_ns:raise ValueError("input changed")
            return raw
        finally:os.close(f)
    finally:os.close(d)
def trim(raw,margin):
    if type(margin) is not int or not 0<=margin<=128:raise ValueError("explicit margin 0..128")
    if not 0<len(raw)<=MAX_BYTES:raise ValueError("input size")
    with Image.open(io.BytesIO(raw),formats=['PNG']) as im:
        w,h=im.size
        if not (1<=w<=1024 and 1<=h<=1024) or im.mode!='RGBA' or getattr(im,'n_frames',1)!=1:raise ValueError("strict single RGBA PNG required")
        if any(k in im.info for k in ('icc_profile','gamma','srgb','chromaticity')):raise ValueError("color-managed input outside supported subset")
        im.load()
        alpha=im.getchannel('A');bbox=alpha.getbbox()
        if not bbox:raise ValueError("empty alpha support")
        x0,y0,x1,y1=bbox
        if min(x0,y0,w-x1,h-y1)<margin:raise ValueError("requested original margin unavailable")
        rect=(x0-margin,y0-margin,x1+margin,y1+margin)
        original_support=sum(alpha.histogram()[1:])
        cropped=im.crop(rect)
        # A detached new image intentionally strips unrelated metadata.
        clean=Image.frombytes('RGBA',cropped.size,cropped.tobytes())
        out=io.BytesIO();clean.save(out,format='PNG',compress_level=6)
        result=out.getvalue()
        with Image.open(io.BytesIO(result),formats=['PNG']) as verify:
            verify.load()
            if verify.mode!='RGBA' or verify.size!=cropped.size or verify.tobytes()!=cropped.tobytes():raise ValueError("decoded crop mismatch")
            ca=verify.getchannel('A')
            if sum(ca.histogram()[1:])!=original_support:raise ValueError("nonzero alpha discarded")
            restored=Image.new('L',(w,h),0);restored.paste(ca,rect[:2])
            if restored.tobytes()!=alpha.tobytes():raise ValueError("alpha restoration mismatch")
        target=[rect[2]-rect[0],rect[3]-rect[1]]
        receipt={'ok':True,'original_size_px':[w,h],'output_size_px':target,'crop_xyxy_exclusive':list(rect),
                 'placement_offset_xy_px':list(rect[:2]),'retained_margin_px':margin,'nonzero_alpha_pixels':original_support,
                 'discarded_canvas_pixels':w*h-target[0]*target[1],'decoded_rgba_crop_exact':True,'alpha_restoration_exact':True,
                 'output_sha256':hashlib.sha256(result).hexdigest(),'visual_quality_verified':False,'publication_authorized':False}
        return result,receipt
def main():
    p=argparse.ArgumentParser();p.add_argument('--root',required=True);p.add_argument('--image',required=True);p.add_argument('--margin',required=True,type=int);a=p.parse_args()
    try:result,receipt=trim(read_local(a.root,a.image),a.margin)
    except (ValueError,OSError,Image.DecompressionBombError,OverflowError,TypeError):
        print(json.dumps({'ok':False,'reason':'invalid_image_or_margin'}),file=sys.stderr);return 2
    sys.stdout.buffer.write(result);print(json.dumps(receipt,allow_nan=False),file=sys.stderr);return 0
if __name__=='__main__':sys.exit(main())
