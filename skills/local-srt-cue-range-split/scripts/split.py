"""Extract an exact contiguous numeric-ID SRT subset without retiming."""
import argparse
import os
import re
import stat
import sys
MAX_BYTES=2*1024*1024
MAX_CUES=5000
TIMING=re.compile(r"([0-9]{2}):([0-9]{2}):([0-9]{2}),([0-9]{3}) --> ([0-9]{2}):([0-9]{2}):([0-9]{2}),([0-9]{3})")


def read_local(path):
    if not isinstance(path,str) or not re.fullmatch(r"[A-Za-z0-9_./-]{1,240}",path) or path.startswith("/"):
        raise ValueError("relative SRT path required")
    parts=path.split("/")
    if any(not p or p.startswith(".") or ".." in p for p in parts) or not parts[-1].lower().endswith(".srt"):
        raise ValueError("unsafe SRT path")
    if any(not hasattr(os,k) for k in ("O_DIRECTORY","O_NOFOLLOW","O_NONBLOCK")) or os.open not in os.supports_dir_fd:
        raise ValueError("safe local access unavailable")
    directory=os.open(".",os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        for part in parts[:-1]:
            child=os.open(part,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=directory)
            os.close(directory);directory=child
        fd=os.open(parts[-1],os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=directory)
        try:
            before=os.fstat(fd)
            if not stat.S_ISREG(before.st_mode) or not 1<=before.st_size<=MAX_BYTES:raise ValueError("invalid bounded file")
            with os.fdopen(fd,"rb",closefd=False) as stream:raw=stream.read(MAX_BYTES+1)
            after=os.fstat(fd)
            if len(raw)!=before.st_size or (after.st_size,after.st_mtime_ns,after.st_ctime_ns)!=(
                before.st_size,before.st_mtime_ns,before.st_ctime_ns):raise ValueError("input changed during read")
            return raw
        finally:os.close(fd)
    finally:os.close(directory)


def ms(parts):
    h,m,s,v=map(int,parts)
    if m>59 or s>59:raise ValueError("invalid time fields")
    return ((h*60+m)*60+s)*1000+v


def parse(raw):
    if not isinstance(raw,bytes) or not 1<=len(raw)<=MAX_BYTES:raise ValueError("size limit")
    text=raw.decode("utf-8-sig").replace("\r\n","\n")
    if "\r" in text or "\ufeff" in text or any(ord(c)<32 and c not in ("\t","\n") or 0x7f<=ord(c)<=0x9f for c in text):
        raise ValueError("unsupported control or line ending")
    blocks=[];group=[]
    for line in text.split("\n"):
        if not line:
            if group:blocks.append(group);group=[]
        else:
            if not line.strip():raise ValueError("ambiguous whitespace line")
            group.append(line)
            if len(group)>202:raise ValueError("line limit")
        if len(blocks)>MAX_CUES:raise ValueError("cue limit")
    if group:blocks.append(group)
    if not 1<=len(blocks)<=MAX_CUES:raise ValueError("invalid cue count")
    seen=set();previous=-1;cues=[]
    for block in blocks:
        if len(block)<3 or not re.fullmatch(r"[0-9]{1,9}",block[0]):raise ValueError("bad cue ID/payload")
        index=block[0];num=int(index)
        if num in seen:raise ValueError("duplicate cue ID")
        seen.add(num)
        timing=TIMING.fullmatch(block[1])
        if not timing:raise ValueError("unsupported timing syntax")
        start,end=ms(timing.groups()[:4]),ms(timing.groups()[4:])
        if start>=end or start<previous:raise ValueError("invalid cue interval/order")
        previous=start;payload=tuple(block[2:])
        if sum(len(v) for v in payload)>10000:raise ValueError("payload limit")
        cues.append((index,block[1],start,end,payload))
    return cues


def split(raw,first,last):
    if type(first) is not int or type(last) is not int or not 0<=first<=last<=999_999_999 or last-first+1>MAX_CUES:
        raise ValueError("invalid explicit cue ID range")
    cues=parse(raw)
    positions=[i for i,row in enumerate(cues) if first<=int(row[0])<=last]
    if not positions or positions!=list(range(positions[0],positions[-1]+1)):
        raise ValueError("requested range absent or not contiguous in source order")
    chosen=[cues[i] for i in positions]
    if [int(c[0]) for c in chosen]!=list(range(first,last+1)):
        raise ValueError("requested numeric IDs missing/out of order")
    out=("\n\n".join("\n".join((ident,timing,*lines)) for ident,timing,_,_,lines in chosen)+"\n").encode("utf-8")
    if parse(out)!=chosen:raise ValueError("selected roundtrip mismatch")
    return out,len(chosen)


def number(value):
    if not re.fullmatch(r"[0-9]{1,9}",value):raise argparse.ArgumentTypeError("numeric cue ID required")
    return int(value)


def main():
    p=argparse.ArgumentParser();p.add_argument("source");p.add_argument("--first-id",required=True,type=number)
    p.add_argument("--last-id",required=True,type=number);args=p.parse_args()
    try:out,count=split(read_local(args.source),args.first_id,args.last_id)
    except (ValueError,UnicodeError,OSError):
        print("SRT extraction refused; verify authorized source and exact contiguous numeric IDs.",file=sys.stderr);return 2
    sys.stdout.buffer.write(out)
    print(f"Extracted {count} cues; exact IDs, timings and text roundtrip verified (no rebase).",file=sys.stderr);return 0
if __name__=="__main__":sys.exit(main())
