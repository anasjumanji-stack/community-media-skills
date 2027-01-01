"""Exact bounded local PCM WAV slot assembly. Binary output is all-or-nothing."""
import argparse,io,json,os,re,stat,sys,wave
MAX_JSON=65536
MAX_BYTES=24*1024*1024
NAME=re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,95}\.wav',re.ASCII)
def object_pairs(pairs):
    d={}
    for k,v in pairs:
        if k in d:raise ValueError("duplicate JSON key")
        d[k]=v
    return d
def integer(v,a,b):
    if type(v) is not int or not a<=v<=b:raise ValueError("invalid integer")
    return v
def parse(raw):
    if not 0<len(raw)<=MAX_JSON:raise ValueError("manifest size")
    d=json.loads(raw.decode('utf-8'),object_pairs_hook=object_pairs)
    if type(d) is not dict or set(d)!={'sample_rate','channels','total_frames','slots'}:raise ValueError("manifest fields")
    rate=integer(d['sample_rate'],8000,48000);channels=integer(d['channels'],1,2)
    total=integer(d['total_frames'],1,rate*120)
    slots=d['slots']
    if type(slots) is not list or not 1<=len(slots)<=64:raise ValueError("slot count")
    out=[];seen=set()
    for v in slots:
        if type(v) is not dict or set(v)!={'file','start','end'}:raise ValueError("slot fields")
        name=v['file']
        if type(name) is not str or not NAME.fullmatch(name) or name in seen:raise ValueError("distinct WAV basename required")
        start=integer(v['start'],0,total-1);end=integer(v['end'],start+1,total)
        out.append((start,end,name));seen.add(name)
    out.sort()
    if any(a[1]>b[0] for a,b in zip(out,out[1:])):raise ValueError("overlapping slots")
    return rate,channels,total,out
def read_clip(rootfd,name,max_remaining):
    fd=os.open(name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=rootfd)
    try:
        info=os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or not 44<=info.st_size<=max_remaining:raise ValueError("input size/type")
        with os.fdopen(fd,'rb',closefd=False) as f:raw=f.read(max_remaining+1)
        after=os.fstat(fd)
        if len(raw)!=info.st_size or after.st_size!=info.st_size or after.st_mtime_ns!=info.st_mtime_ns:raise ValueError("input changed")
        return raw
    finally:os.close(fd)
def decode(raw,rate,channels):
    with wave.open(io.BytesIO(raw),'rb') as f:
        if (f.getframerate(),f.getnchannels(),f.getsampwidth(),f.getcomptype())!=(rate,channels,2,'NONE'):raise ValueError("incompatible PCM")
        frames=f.getnframes()
        if not 1<=frames<=rate*120:raise ValueError("input frame count")
        payload=f.readframes(frames)
        if len(payload)!=frames*channels*2:raise ValueError("truncated PCM")
        return frames,payload
def assemble(root,raw):
    rate,c,total,slots=parse(raw);size=c*2;out=bytearray(total*size);copies=[];remaining=MAX_BYTES
    rootfd=os.open(root,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        for start,end,name in slots:
            data=read_clip(rootfd,name,remaining);remaining-=len(data)
            frames,payload=decode(data,rate,c)
            if frames>end-start:raise ValueError("clip exceeds declared slot")
            a=start*size;b=(start+frames)*size;out[a:b]=payload;copies.append((a,b,payload))
    finally:os.close(rootfd)
    cursor=0
    for a,b,payload in copies:
        if any(out[cursor:a]) or out[a:b]!=payload:raise ValueError("internal PCM copy mismatch")
        cursor=b
    if any(out[cursor:]):raise ValueError("nonzero tail")
    stream=io.BytesIO()
    with wave.open(stream,'wb') as w:
        w.setnchannels(c);w.setsampwidth(2);w.setframerate(rate);w.writeframes(out)
    result=stream.getvalue()
    if decode(result,rate,c)!=(total,bytes(out)):raise ValueError("WAV verification failed")
    return result
def main():
    p=argparse.ArgumentParser();p.add_argument('--root',required=True);args=p.parse_args()
    try:result=assemble(args.root,sys.stdin.buffer.read(MAX_JSON+1))
    except (ValueError,OSError,UnicodeError,EOFError,wave.Error,TypeError,OverflowError):
        print(json.dumps({'ok':False,'reason':'invalid_manifest_or_incompatible_input'}),file=sys.stderr);return 2
    sys.stdout.buffer.write(result);return 0
if __name__=='__main__':sys.exit(main())
