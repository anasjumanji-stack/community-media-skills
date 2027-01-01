"""Apply an explicit uniform signed SRT time offset, preserving ordered cue content."""
import argparse
import os
import re
import stat
import sys

MAX_BYTES=2*1024*1024
MAX_CUES=5000
MAX_MS=359_999_999
TIME=re.compile(r"([0-9]{2}):([0-9]{2}):([0-9]{2}),([0-9]{3}) --> ([0-9]{2}):([0-9]{2}):([0-9]{2}),([0-9]{3})")


def safe_path(path):
    if not isinstance(path,str) or not re.fullmatch(r"[A-Za-z0-9_./-]{1,240}",path) or path.startswith("/"):
        raise ValueError("relative SRT path required")
    parts=path.split("/")
    if any(not p or p.startswith(".") or ".." in p for p in parts) or not parts[-1].lower().endswith(".srt"):
        raise ValueError("unsafe SRT path")
    return parts


def read_srt(path):
    parts=safe_path(path)
    if any(not hasattr(os,key) for key in ("O_DIRECTORY","O_NOFOLLOW","O_NONBLOCK")) or os.open not in os.supports_dir_fd:
        raise ValueError("safe file access unavailable")
    directory=os.open(".",os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        for part in parts[:-1]:
            child=os.open(part,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=directory)
            os.close(directory);directory=child
        fd=os.open(parts[-1],os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=directory)
        try:
            before=os.fstat(fd)
            if not stat.S_ISREG(before.st_mode) or not 1<=before.st_size<=MAX_BYTES:
                raise ValueError("invalid bounded regular file")
            with os.fdopen(fd,"rb",closefd=False) as stream:data=stream.read(MAX_BYTES+1)
            after=os.fstat(fd)
            if len(data)!=before.st_size or (after.st_size,after.st_mtime_ns,after.st_ctime_ns)!=(
                before.st_size,before.st_mtime_ns,before.st_ctime_ns):
                raise ValueError("source changed during read")
            return data
        finally:os.close(fd)
    finally:os.close(directory)


def to_ms(parts):
    h,m,s,ms=map(int,parts)
    if m>59 or s>59:raise ValueError("invalid minute/second")
    return ((h*60+m)*60+s)*1000+ms


def encode_time(ms):
    if not 0<=ms<=MAX_MS:raise ValueError("time outside canonical range")
    h,rest=divmod(ms,3_600_000);m,rest=divmod(rest,60_000);s,v=divmod(rest,1000)
    return f"{h:02}:{m:02}:{s:02},{v:03}"


def blocks(text):
    group=[]
    for line in text.split("\n"):
        if line=="":
            if group:yield group;group=[]
        else:
            if not line.strip():raise ValueError("ambiguous whitespace-only line")
            group.append(line)
            if len(group)>202:raise ValueError("cue line limit")
    if group:yield group


def parse_srt(raw):
    if not isinstance(raw,bytes) or not 1<=len(raw)<=MAX_BYTES:raise ValueError("input size limit")
    text=raw.decode("utf-8-sig").replace("\r\n","\n")
    if "\r" in text or "\ufeff" in text or any(
        ord(ch)<32 and ch not in ("\n","\t") or 0x7f<=ord(ch)<=0x9f for ch in text):
        raise ValueError("unsupported control/line ending")
    cues=[]
    seen=set()
    previous=-1
    for block in blocks(text):
        if len(block)<3 or not re.fullmatch(r"[0-9]{1,9}",block[0]):
            raise ValueError("invalid cue ID/payload")
        index=block[0]
        if int(index) in seen:raise ValueError("duplicate cue ID")
        seen.add(int(index))
        found=TIME.fullmatch(block[1])
        if not found:raise ValueError("unsupported cue timing")
        start,end=to_ms(found.groups()[:4]),to_ms(found.groups()[4:])
        if start>=end or start<previous:raise ValueError("invalid cue order/interval")
        previous=start
        lines=tuple(block[2:])
        if sum(len(line) for line in lines)>10000:raise ValueError("payload limit")
        cues.append((index,start,end,lines))
        if len(cues)>MAX_CUES:raise ValueError("cue count limit")
    if not cues:raise ValueError("empty track")
    return cues


def uniform_shift(raw,offset,duration=None):
    if type(offset) is not int or not -MAX_MS<=offset<=MAX_MS:
        raise ValueError("invalid explicit signed offset")
    if duration is not None and (type(duration) is not int or not 1<=duration<=MAX_MS):
        raise ValueError("invalid optional duration")
    cues=parse_srt(raw)
    cap=MAX_MS if duration is None else duration
    shifted=[]
    for ident,start,end,lines in cues:
        a,b=start+offset,end+offset
        if not 0<=a<b<=cap:raise ValueError("shift would exceed permitted duration/range")
        shifted.append((ident,a,b,lines))
    formatted="\n\n".join("\n".join((ident,encode_time(a)+" --> "+encode_time(b),*lines))
                             for ident,a,b,lines in shifted)+"\n"
    output=formatted.encode("utf-8")
    parsed=parse_srt(output)
    if parsed!=shifted or [(i,a-offset,b-offset,lines) for i,a,b,lines in parsed]!=cues:
        raise ValueError("shift roundtrip mismatch")
    return output,len(cues)


def signed_ms(value):
    if not re.fullmatch(r"[+-]?[0-9]{1,10}",value):
        raise argparse.ArgumentTypeError("integer milliseconds required")
    return int(value)


def main():
    p=argparse.ArgumentParser(description="Explicit uniform signed SRT shift to stdout.")
    p.add_argument("source");p.add_argument("--shift-ms",type=signed_ms,required=True)
    p.add_argument("--duration-ms",type=signed_ms)
    args=p.parse_args()
    try:out,count=uniform_shift(read_srt(args.source),args.shift_ms,args.duration_ms)
    except (ValueError,UnicodeError,OSError):
        print("SRT shift refused; verify authorized source, strict cue format, explicit offset and range.",file=sys.stderr)
        return 2
    sys.stdout.buffer.write(out)
    print(f"Shifted {count} cues by exactly {args.shift_ms} ms; IDs, durations and text roundtrip verified.",file=sys.stderr)
    return 0


if __name__=="__main__":sys.exit(main())
