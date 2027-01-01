#!/usr/bin/env python3
"""Create measured PCM min/max waveform PNG, no-clobber local output, no audio edit."""
import argparse,hashlib,json,math,os,struct,sys,wave,zlib
from pcm_io import ReviewError,open_wav,read_meta,sample_values
from output_new import validate_output,open_new_output
MAX_BINS=1600

def params(start,end,bin_frames,output):
    if any(type(x) is not int for x in (start,end,bin_frames)) or not 0<=start<end<=32_000_000 or not 1<=bin_frames<=65536:
        raise ReviewError("invalid_selected_frames_or_bin_frames")
    if (end-start+bin_frames-1)//bin_frames>MAX_BINS:raise ReviewError("waveform_bin_count_bound")
    validate_output(output,".png")

# Small original 5x7 bitmap font; no font dependency, external assets or text raster tool.
FONT={
"0":("01110","10001","10011","10101","11001","10001","01110"),
"1":("00100","01100","00100","00100","00100","00100","01110"),
"2":("01110","10001","00001","00010","00100","01000","11111"),
"3":("11110","00001","00001","01110","00001","00001","11110"),
"4":("00010","00110","01010","10010","11111","00010","00010"),
"5":("11111","10000","10000","11110","00001","00001","11110"),
"6":("01110","10000","10000","11110","10001","10001","01110"),
"7":("11111","00001","00010","00100","01000","01000","01000"),
"8":("01110","10001","10001","01110","10001","10001","01110"),
"9":("01110","10001","10001","01111","00001","00001","01110"),
"A":("01110","10001","10001","11111","10001","10001","10001"),
"B":("11110","10001","10001","11110","10001","10001","11110"),
"C":("01111","10000","10000","10000","10000","10000","01111"),
"D":("11110","10001","10001","10001","10001","10001","11110"),
"E":("11111","10000","10000","11110","10000","10000","11111"),
"F":("11111","10000","10000","11110","10000","10000","10000"),
"G":("01111","10000","10000","10111","10001","10001","01111"),
"H":("10001","10001","10001","11111","10001","10001","10001"),
"I":("11111","00100","00100","00100","00100","00100","11111"),
"J":("00111","00010","00010","00010","00010","10010","01100"),
"K":("10001","10010","10100","11000","10100","10010","10001"),
"L":("10000","10000","10000","10000","10000","10000","11111"),
"M":("10001","11011","10101","10101","10001","10001","10001"),
"N":("10001","11001","10101","10011","10001","10001","10001"),
"O":("01110","10001","10001","10001","10001","10001","01110"),
"P":("11110","10001","10001","11110","10000","10000","10000"),
"Q":("01110","10001","10001","10001","10101","10010","01101"),
"R":("11110","10001","10001","11110","10100","10010","10001"),
"S":("01111","10000","10000","01110","00001","00001","11110"),
"T":("11111","00100","00100","00100","00100","00100","00100"),
"U":("10001","10001","10001","10001","10001","10001","01110"),
"V":("10001","10001","10001","10001","10001","01010","00100"),
"W":("10001","10001","10001","10101","10101","11011","10001"),
"X":("10001","10001","01010","00100","01010","10001","10001"),
"Y":("10001","10001","01010","00100","00100","00100","00100"),
"Z":("11111","00001","00010","00100","01000","10000","11111"),
".":("00000","00000","00000","00000","00000","01100","01100"),
":":("00000","01100","01100","00000","01100","01100","00000"),
"-":("00000","00000","00000","11111","00000","00000","00000"),
"+":("00000","00100","00100","11111","00100","00100","00000"),
"/":("00001","00010","00010","00100","01000","01000","10000"),
"[":("01110","01000","01000","01000","01000","01000","01110"),
")":("01100","00100","00010","00010","00010","00100","01100"),
" ":("00000",)*7}
def png_chunk(kind,data):
    return struct.pack(">I",len(data))+kind+data+struct.pack(">I",zlib.crc32(kind+data)&0xffffffff)
def draw_png(ch,bits,rate,start,end,bin_frames,bins):
    n=len(bins);plot_width=max(480,n*2);W=plot_width+126;H=92+ch*94
    canvas=bytearray(bytes((18,27,37))*(W*H))
    def rect(x1,y1,x2,y2,c):
        x1=max(0,min(W,x1));x2=max(0,min(W,x2));y1=max(0,min(H,y1));y2=max(0,min(H,y2))
        if x2<=x1 or y2<=y1:return
        row=bytes(c)*(x2-x1)
        for y in range(y1,y2):canvas[(y*W+x1)*3:(y*W+x2)*3]=row
    def text(x,y,s,c=(230,240,242),scale=2):
        for char in s.upper():
            glyph=FONT.get(char,FONT[" "])
            for j,row in enumerate(glyph):
                for i,value in enumerate(row):
                    if value=="1":rect(x+i*scale,y+j*scale,x+(i+1)*scale,y+(j+1)*scale,c)
            x+=6*scale
    left=100;right=left+plot_width;fs=1<<(bits-1)
    text(12,8,"PCM MIN/MAX  -  EXACT SAMPLE BINS",scale=2)
    text(12,29,f"FRAME [{start}:{end})  BIN {bin_frames}",scale=1)
    text(12,40,f"SEC {start/rate:.6f} - {end/rate:.6f}  {rate} HZ",scale=1)
    colors=[(69,206,191),(238,171,83),(117,160,236),(217,128,193),(144,215,113),(240,121,103),(151,205,222),(221,206,109)]
    for j in range(ch):
        top=62+j*94;mid=top+38;half=32
        rect(left,top,right,top+76,(29,42,52))
        rect(left,mid,right,mid+1,(140,147,152))
        text(8,mid-8,f"CH {j+1}",scale=2)
        text(8,top+2,"+FS",c=(166,182,189),scale=1)
        text(8,mid+3,"ZERO",c=(166,182,189),scale=1)
        text(8,top+65,"-FS",c=(166,182,189),scale=1)
        for k,b in enumerate(bins):
            mn,mx=b["channels"][j]["min_sample_code"],b["channels"][j]["max_sample_code"]
            x1=left+(k*plot_width)//n;x2=left+((k+1)*plot_width)//n
            hi=mid-round(mx/fs*half);lo=mid-round(mn/fs*half)
            rect(x1,min(hi,lo),max(x1+1,x2),max(hi,lo)+1,colors[j])
        # Baseline at left and right remains explicit even when signal is exactly zero.
        rect(left-5,mid,right if n==0 else left,mid+1,(205,214,215));rect(right,mid,right+6,mid+1,(205,214,215))
    text(12,H-17,"ZERO LINE = DIGITAL ZERO  /  NO AUDIO CHANGE",scale=1)
    scan=b"".join(b"\x00"+canvas[y*W*3:(y+1)*W*3] for y in range(H))
    data=b"\x89PNG\r\n\x1a\n"+png_chunk(b"IHDR",struct.pack(">IIBBBBB",W,H,8,2,0,0,0))+png_chunk(b"IDAT",zlib.compress(scan,6))+png_chunk(b"IEND",b"")
    return data,W,H
def measure(handle,start,end,bin_frames):
    try:
        with wave.open(handle,"rb") as f:
            ch,w,rate,frames=read_meta(f)
            if end>frames:raise ReviewError("selected_range_outside_wave")
            f.setpos(start);pos=start;rows=[]
            while pos<end:
                k=min(bin_frames,end-pos);raw=f.readframes(k)
                if len(raw)!=k*ch*w:raise ReviewError("truncated_pcm_data")
                mins=[1<<31]*ch;maxs=[-(1<<31)]*ch
                for i,v in enumerate(sample_values(raw,w)):j=i%ch;mins[j]=min(mins[j],v);maxs[j]=max(maxs[j],v)
                rows.append(dict(start_frame=pos,end_frame_exclusive=pos+k,channels=[dict(channel=j+1,min_sample_code=mins[j],max_sample_code=maxs[j]) for j in range(ch)]))
                pos+=k
    except (wave.Error,EOFError,OSError,ValueError,OverflowError) as e:raise ReviewError("invalid_or_unsupported_wave") from e
    return ch,w,rate,rows
def preview(root,relative,start,end,bin_frames,output):
    params(start,end,bin_frames,output)
    with open_wav(root,relative) as f:ch,w,rate,rows=measure(f,start,end,bin_frames)
    data,W,H=draw_png(ch,w*8,rate,start,end,bin_frames,rows)
    with open_new_output(root,output,".png") as f:
        try:f.write(data);f.flush();os.fsync(f.fileno());f.seek(0);check=f.read()
        except OSError as e:raise ReviewError("new_output_io_failed_may_be_partial") from e
        if check!=data:raise ReviewError("new_output_verification_failed")
    return dict(status="complete",output=output,png_sha256=hashlib.sha256(data).hexdigest(),png_width=W,png_height=H,
                channels=ch,bits_per_sample=w*8,sample_rate_hz=rate,start_frame=start,end_frame_exclusive=end,
                start_seconds=round(start/rate,8),end_seconds=round(end/rate,8),bin_frames=bin_frames,bin_count=len(rows),bins=rows,
                limits="measured per-channel integer PCM min/max per fixed frame bin; image is a waveform envelope, not interpolation, perceptual silence or audio quality")
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--root",required=True);p.add_argument("--wave",required=True);p.add_argument("--start-frame",required=True,type=int);p.add_argument("--end-frame-exclusive",required=True,type=int);p.add_argument("--bin-frames",required=True,type=int);p.add_argument("--output",required=True);a=p.parse_args()
    try:r=preview(a.root,a.wave,a.start_frame,a.end_frame_exclusive,a.bin_frames,a.output);code=0
    except ReviewError as e:code,r=2,dict(status="invalid_or_unavailable",reason=str(e))
    print(json.dumps(r,allow_nan=False,separators=(",",":")));return code
if __name__=="__main__":sys.exit(main())
