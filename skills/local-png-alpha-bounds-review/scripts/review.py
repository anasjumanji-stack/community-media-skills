"""Exact thresholded alpha geometry on one bounded local RGBA PNG."""
import argparse,io,json,os,re,stat,sys
from PIL import Image
MAX_BYTES=4*1024*1024
NAME=re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,95}\.png',re.ASCII)
def integer(v,a,b):
    if type(v) is not int or not a<=v<=b:raise ValueError("invalid integer")
    return v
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
def review(raw,threshold,minimum_margin=None):
    threshold=integer(threshold,1,255)
    if minimum_margin is not None:minimum_margin=integer(minimum_margin,0,1024)
    if not 0<len(raw)<=MAX_BYTES:raise ValueError("PNG size")
    with Image.open(io.BytesIO(raw),formats=['PNG']) as im:
        w,h=im.size
        if not (1<=w<=1024 and 1<=h<=1024) or im.mode!='RGBA' or getattr(im,'n_frames',1)!=1:raise ValueError("strict single bounded RGBA PNG required")
        im.load()
        alpha=im.getchannel('A')
        hist=alpha.histogram()
        mask=alpha.point([0 if v<threshold else 255 for v in range(256)])
        bbox=mask.getbbox()
        selected=sum(hist[threshold:])
        if bool(bbox)!=bool(selected) or sum(hist)!=w*h:raise ValueError("alpha invariant")
        if bbox:
            x0,y0,x1,y1=bbox
            margins={'left':x0,'top':y0,'right':w-x1,'bottom':h-y1}
            flags=[side for side in ('left','top','right','bottom') if minimum_margin is not None and margins[side]<minimum_margin]
        else:margins=None;flags=None
        return {'ok':True,'size_px':[w,h],'threshold':threshold,'minimum_margin_px':minimum_margin,
                'pixel_counts':{'fully_transparent':hist[0],'partial_alpha':sum(hist[1:255]),'fully_opaque':hist[255],'selected_support':selected},
                'bounds_xyxy_exclusive':list(bbox) if bbox else None,'margins_px':margins,'below_minimum_margin_edges':flags,
                'review_status':'EMPTY_SUPPORT_REVIEW' if not bbox else 'MARGIN_REVIEW' if flags else 'MEASURED_REVIEW',
                'visual_quality_verified':False,'placement_approved':False}
def main():
    p=argparse.ArgumentParser();p.add_argument('--root',required=True);p.add_argument('--image',required=True);p.add_argument('--threshold',type=int,required=True);p.add_argument('--minimum-margin',type=int);a=p.parse_args()
    try:r=review(read_local(a.root,a.image),a.threshold,a.minimum_margin)
    except (ValueError,OSError,Image.DecompressionBombError,OverflowError,TypeError):
        print(json.dumps({'ok':False,'reason':'invalid_or_unsupported_image'}));return 2
    print(json.dumps(r,indent=2,allow_nan=False));return 0
if __name__=='__main__':sys.exit(main())
