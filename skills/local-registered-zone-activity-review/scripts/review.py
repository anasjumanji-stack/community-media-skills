import argparse
import io
import json
import math
import os
import re
import stat
import struct
import sys
import zlib
from PIL import Image

MAX = 4 * 1024 * 1024
NAME = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,95}\.png', re.ASCII)
FORBIDDEN = {b'acTL', b'fcTL', b'fdAT', b'iCCP', b'gAMA', b'cHRM', b'sRGB', b'tRNS', b'cICP', b'mDCv', b'cLLi'}

def unique(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise ValueError('duplicate key')
        out[k] = v
    return out

def integer(v, lo, hi):
    if type(v) is not int or not lo <= v <= hi:
        raise ValueError('integer')
    return v

def number(v, lo, hi):
    if type(v) not in (int, float) or not math.isfinite(v) or not lo <= v <= hi:
        raise ValueError('number')
    return float(v)

def rect(v):
    if type(v) is not list or len(v) != 4:
        raise ValueError('rectangle')
    x,y,r,b = [integer(n,0,2048) for n in v]
    if not 1 <= r-x <= 512 or not 1 <= b-y <= 512:
        raise ValueError('ROI size')
    return x,y,r,b

def overlap(a,b):
    return max(a[0],b[0]) < min(a[2],b[2]) and max(a[1],b[1]) < min(a[3],b[3])

def read(fd,name):
    if type(name) is not str or not NAME.fullmatch(name):
        raise ValueError('PNG basename')
    f = os.open(name, os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=fd)
    try:
        before = os.fstat(f)
        if not stat.S_ISREG(before.st_mode) or not 33 <= before.st_size <= MAX:
            raise ValueError('file size/type')
        with os.fdopen(f,'rb',closefd=False) as stream:
            raw = stream.read(MAX+1)
        after = os.fstat(f)
        if len(raw) != before.st_size or (after.st_size,after.st_mtime_ns) != (before.st_size,before.st_mtime_ns):
            raise ValueError('input changed')
        return raw
    finally:
        os.close(f)

def inspect_chunks(raw):
    cursor=8; ended=False; seen_ihdr=False; seen_idat=False; count=0
    while cursor < len(raw):
        count += 1
        if count > 10000 or len(raw)-cursor < 12:
            raise ValueError('malformed PNG chunk')
        n, kind = struct.unpack_from('>I4s',raw,cursor)
        end = cursor+12+n
        if end > len(raw) or kind in FORBIDDEN:
            raise ValueError('unsupported or truncated PNG chunk')
        payload = raw[cursor+8:cursor+8+n]
        expected = struct.unpack_from('>I',raw,cursor+8+n)[0]
        if zlib.crc32(kind+payload)&0xffffffff != expected:
            raise ValueError('PNG CRC mismatch')
        if kind == b'IHDR':
            if seen_ihdr or cursor != 8 or n != 13:
                raise ValueError('invalid IHDR')
            seen_ihdr=True
        elif kind == b'IDAT':
            seen_idat=True
        elif kind == b'IEND':
            if n != 0 or end != len(raw):
                raise ValueError('invalid IEND')
            ended=True
            break
        cursor=end
    if not (seen_ihdr and seen_idat and ended):
        raise ValueError('incomplete PNG')

def decode(raw):
    if raw[:16] != b'\x89PNG\r\n\x1a\n\x00\x00\x00\x0dIHDR':
        raise ValueError('PNG header')
    w,h,depth,color = struct.unpack('>IIBB',raw[16:26])
    if not (1<=w<=2048 and 1<=h<=2048 and depth==8 and color==2):
        raise ValueError('RGB8 required')
    inspect_chunks(raw)
    with Image.open(io.BytesIO(raw),formats=('PNG',)) as im:
        if im.mode!='RGB' or im.size!=(w,h) or im.n_frames!=1:
            raise ValueError('unsupported PNG')
        im.verify()
    with Image.open(io.BytesIO(raw),formats=('PNG',)) as im:
        im.load()
        return im.copy()

def crop(im,box,offset):
    x,y,r,b=box; dx,dy=offset
    box=(x+dx,y+dy,r+dx,b+dy)
    if not (0<=box[0]<box[2]<=im.width and 0<=box[1]<box[3]<=im.height):
        raise ValueError('out of bounds translated ROI')
    return im.crop(box).tobytes()

def activity(a,b,delta):
    if len(a)!=len(b) or not len(a) or len(a)%3:
        raise ValueError('ROI byte count')
    changed=sum(max(abs(a[i+j]-b[i+j]) for j in range(3))>=delta for i in range(0,len(a),3))
    return changed/(len(a)//3)

def review(root,raw):
    if not 0<len(raw)<=65536:
        raise ValueError('manifest size')
    d=json.loads(raw.decode('utf-8'),object_pairs_hook=unique)
    if type(d) is not dict or set(d)!={'target_rect','control_rect','rgb_delta','target_min_fraction','control_max_fraction','max_gap_ms','frames'}:
        raise ValueError('fields')
    target,control=rect(d['target_rect']),rect(d['control_rect'])
    if overlap(target,control):
        raise ValueError('overlapping ROIs')
    delta=integer(d['rgb_delta'],1,255)
    minimum=number(d['target_min_fraction'],0.000001,1)
    maximum=number(d['control_max_fraction'],0,1)
    gap=integer(d['max_gap_ms'],1,10000)
    if maximum>=minimum:
        raise ValueError('control must be lower than minimum')
    frames=d['frames']
    if type(frames) is not list or not 3<=len(frames)<=12:
        raise ValueError('frame count')
    parsed=[];old_i=old_t=-1;seen=set();missing=False;large_gap=False
    for pos,row in enumerate(frames):
        if type(row) is not dict or set(row)!={'index','time_ms','image','offset'}:
            raise ValueError('frame fields')
        i,t=integer(row['index'],0,10**8),integer(row['time_ms'],0,10**9)
        if i<=old_i or t<=old_t:
            raise ValueError('frame/time order')
        if old_t>=0 and t-old_t>gap:
            large_gap=True
        old_i,old_t=i,t
        name,offset=row['image'],row['offset']
        if name is None or offset is None:
            if name is not None or offset is not None:
                raise ValueError('partial missing')
            missing=True
            continue
        if type(name) is not str or not NAME.fullmatch(name) or name in seen:
            raise ValueError('distinct PNG basename required')
        seen.add(name)
        if type(offset) is not list or len(offset)!=2:
            raise ValueError('offset')
        offset=tuple(integer(n,-2048,2048) for n in offset)
        if pos==0 and offset!=(0,0):
            raise ValueError('baseline offset')
        parsed.append((i,t,name,offset))
    if missing or large_gap:
        return {'status':'UNKNOWN','reason':'missing_frame_or_excessive_sample_gap','visual_approval':False}
    fd=os.open(root,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    prior=None;size=None;out=[]
    try:
        for i,t,name,offset in parsed:
            im=decode(read(fd,name))
            if size is not None and im.size!=size:
                raise ValueError('frame size mismatch')
            size=im.size
            a,b=crop(im,target,offset),crop(im,control,offset)
            if prior is not None:
                pi,pt,pa,pb=prior
                ta,ca=activity(pa,a,delta),activity(pb,b,delta)
                status='CONTROL_UNSTABLE' if ca>maximum else 'TARGET_ACTIVITY_WITH_STABLE_CONTROL' if ta>=minimum else 'TARGET_LOW_ACTIVITY'
                out.append({'from_index':pi,'to_index':i,'gap_ms':t-pt,'target_changed_fraction':ta,'control_changed_fraction':ca,'status':status})
            prior=(i,t,a,b)
    finally:
        os.close(fd)
    return {'status':'MEASURED_INTERVALS','intervals':out,'visual_approval':False}

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--root',required=True)
    args=p.parse_args()
    try:
        out=review(args.root,sys.stdin.buffer.read(65537))
    except (ValueError,TypeError,OverflowError,UnicodeError,RecursionError,OSError,EOFError,Image.DecompressionBombError,struct.error):
        print('{"status":"INVALID_INPUT","visual_approval":false}')
        return 2
    print(json.dumps(out))
    return 1 if out['status']=='UNKNOWN' else 0

if __name__=='__main__':
    sys.exit(main())
