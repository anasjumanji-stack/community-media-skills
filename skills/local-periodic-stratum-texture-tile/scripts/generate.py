import argparse
import hashlib
import io
import json
import sys
from PIL import Image

MASK=(1<<32)-1
SIZES=(64,128,256,512)
PALETTE=((86,65,52),(151,112,78),(182,143,103),(110,84,67),(155,111,81),(204,163,119),(135,98,72),(96,76,63))

def mix(v):
    v=(v^(v>>16))*0x45d9f3b&MASK
    v=(v^(v>>16))*0x45d9f3b&MASK
    return (v^(v>>16))&MASK

def lattice(seed,g):
    return tuple(tuple((mix((seed^(x*0x9e3779b9)^(y*0x85ebca6b))&MASK)&255)-128 for x in range(g)) for y in range(g))

def smooth(q):
    return (3*q*q*256-2*q*q*q+32768)//65536

def lerp(a,b,w):
    return a+((b-a)*w)//256

def noise(grid,size,x,y):
    g=len(grid)
    cell=size//g
    ix,rx=divmod(x,cell)
    iy,ry=divmod(y,cell)
    wx,wy=smooth(rx*256//cell),smooth(ry*256//cell)
    u=lerp(grid[iy%g][ix%g],grid[iy%g][(ix+1)%g],wx)
    v=lerp(grid[(iy+1)%g][ix%g],grid[(iy+1)%g][(ix+1)%g],wx)
    return lerp(u,v,wy)

class Tile:
    def __init__(self,size,seed):
        if type(size) is not int or size not in SIZES or type(seed) is not int or not 0<=seed<=MASK:
            raise ValueError('size/seed')
        self.size=size
        self.seed=seed
        self.grids=tuple(lattice((seed+7919*i)&MASK,g) for i,g in enumerate((4,8,16,32)))

    def pixel(self,x,y):
        size=self.size
        a,b,c,d=self.grids
        bend=(noise(a,size,x,0)*size)//1024+(noise(b,size,x,0)*size)//2048
        broad=noise(b,size,x,y)
        detail=noise(c,size,x,y)
        grain=noise(d,size,x,y)
        phase=(2*y+bend+broad//16)%size
        index,rem=divmod(phase*len(PALETTE),size)
        weight=smooth(rem*256//size)
        shade=(broad*18+detail*12+grain*9)//128
        return tuple(max(0,min(255,lerp(u,v,weight)+shade)) for u,v in zip(PALETTE[index],PALETTE[(index+1)%len(PALETTE)]))

def delta(a,b):
    return max(abs(u-v) for u,v in zip(a,b))

def seam_stats(im):
    n=im.width
    p=im.load()
    horizontal=[delta(p[0,y],p[n-1,y]) for y in range(n)]
    vertical=[delta(p[x,0],p[x,n-1]) for x in range(n)]
    def stats(values):
        count=total=maximum=0
        for x in values:
            count+=1
            total+=x
            maximum=max(maximum,x)
        return {'max_channel_step_mean':total/count,'max_channel_step_max':maximum,'pairs':count}
    return {'wrap_horizontal':stats(horizontal),'wrap_vertical':stats(vertical),'interior_horizontal':stats(delta(p[x,y],p[x+1,y]) for y in range(n) for x in range(n-1)),'interior_vertical':stats(delta(p[x,y],p[x,y+1]) for y in range(n-1) for x in range(n))}

def generate(size,seed):
    tile=Tile(size,seed)
    if any(tile.pixel(0,k)!=tile.pixel(size,k) or tile.pixel(k,0)!=tile.pixel(k,size) for k in range(size)):
        raise ValueError('period proof failed')
    pixels=bytes(v for y in range(size) for x in range(size) for v in tile.pixel(x,y))
    im=Image.frombytes('RGB',(size,size),pixels)
    stream=io.BytesIO()
    im.save(stream,'PNG')
    raw=stream.getvalue()
    with Image.open(io.BytesIO(raw),formats=('PNG',)) as decoded:
        decoded.load()
        if decoded.mode!='RGB' or decoded.size!=(size,size) or decoded.tobytes()!=pixels:
            raise ValueError('decoded output mismatch')
        seams=seam_stats(decoded)
    return raw,{'ok':True,'seed':seed,'size':[size,size],'raw_rgb_sha256':hashlib.sha256(pixels).hexdigest(),'png_sha256':hashlib.sha256(raw).hexdigest(),'period_boundary_sample_match':True,'decoded_rgb_verified':True,'adjacency':seams,'visual_approval':False}

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--size',type=int,required=True)
    p.add_argument('--seed',type=int,required=True)
    a=p.parse_args()
    try:
        raw,receipt=generate(a.size,a.seed)
    except (ValueError,TypeError,OverflowError,OSError):
        print('{"ok":false,"reason":"invalid_parameters_or_output_verification"}',file=sys.stderr)
        return 2
    print(json.dumps(receipt),file=sys.stderr)
    sys.stdout.buffer.write(raw)
    return 0

if __name__=='__main__':
    sys.exit(main())
