"""Apply explicitly selected uniform integer-ms shift to a plain local WebVTT."""
import argparse
import os
import re
import stat
import sys
MAX_BYTES=2*1024*1024
MAX_CUES=5000
MAX_MS=359_999_999
STAMP=re.compile(r"(?:(?P<h>[0-9]{2}):)?(?P<m>[0-9]{2}):(?P<s>[0-9]{2})\.(?P<ms>[0-9]{3})")


def read_local(path):
    if not isinstance(path,str) or not re.fullmatch(r"[A-Za-z0-9_./-]{1,240}",path) or path.startswith("/"):
        raise ValueError("relative VTT path required")
    parts=path.split("/")
    if any(not p or p.startswith(".") or ".." in p for p in parts) or not parts[-1].lower().endswith(".vtt"):
        raise ValueError("unsafe VTT path")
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


def timestamp(value):
    m=STAMP.fullmatch(value)
    if not m:raise ValueError("unsupported timestamp syntax")
    h=int(m["h"] or 0);minute=int(m["m"]);s=int(m["s"]);v=int(m["ms"])
    if minute>59 or s>59:raise ValueError("time component overflow")
    return ((h*60+minute)*60+s)*1000+v


def canonical(ms):
    if not 0<=ms<=MAX_MS:raise ValueError("timestamp outside range")
    h,rest=divmod(ms,3_600_000);m,rest=divmod(rest,60_000);s,v=divmod(rest,1000)
    return f"{h:02}:{m:02}:{s:02}.{v:03}"


def parse(raw):
    if not isinstance(raw,bytes) or not 1<=len(raw)<=MAX_BYTES:raise ValueError("invalid input size")
    text=raw.decode("utf-8-sig").replace("\r\n","\n")
    if "\r" in text or "\ufeff" in text or any(ord(c)<32 and c not in ("\t","\n") or 0x7f<=ord(c)<=0x9f for c in text):
        raise ValueError("unsupported control or newline")
    if not text.startswith("WEBVTT\n\n"):raise ValueError("unsupported WebVTT header")
    blocks=[];group=[]
    for line in text[len("WEBVTT\n\n"):].split("\n"):
        if not line:
            if group:blocks.append(group);group=[]
        else:
            if not line.strip():raise ValueError("ambiguous whitespace line")
            group.append(line)
            if len(group)>202:raise ValueError("line limit")
        if len(blocks)>MAX_CUES:raise ValueError("cue limit")
    if group:blocks.append(group)
    if not 1<=len(blocks)<=MAX_CUES:raise ValueError("invalid cue count")
    cues=[];numbered=None;seen=set();previous=-1
    for block in blocks:
        has_id=bool(re.fullmatch(r"[0-9]{1,9}",block[0]))
        if numbered is None:numbered=has_id
        if has_id!=numbered:raise ValueError("mixed cue ID styles")
        if has_id:
            if len(block)<3:raise ValueError("missing cue text")
            index=block[0]
            if int(index) in seen:raise ValueError("duplicate cue ID")
            seen.add(int(index));timing=block[1];lines=tuple(block[2:])
        else:
            if len(block)<2:raise ValueError("missing cue text")
            index=None;timing=block[0];lines=tuple(block[1:])
        parts=timing.split(" --> ")
        if len(parts)!=2:raise ValueError("unsupported timing/settings")
        a,b=map(timestamp,parts)
        if a>=b or a<previous:raise ValueError("invalid cue order/timing")
        previous=a
        if len(lines)>200 or sum(len(x) for x in lines)>10000 or any("-->" in x or "<" in x or ">" in x for x in lines):
            raise ValueError("unsupported payload")
        cues.append((index,a,b,lines))
    return cues


def shift(raw,offset,duration=None):
    if type(offset) is not int or not -MAX_MS<=offset<=MAX_MS:raise ValueError("invalid signed offset")
    if duration is not None and (type(duration) is not int or not 1<=duration<=MAX_MS):raise ValueError("invalid optional duration")
    original=parse(raw);cap=MAX_MS if duration is None else duration
    expected=[];blocks=[]
    for i,a,b,lines in original:
        a+=offset;b+=offset
        if not 0<=a<b<=cap:raise ValueError("shift outside allowed range")
        expected.append((i,a,b,lines))
        blocks.append("\n".join(((i,) if i is not None else ())+ (canonical(a)+" --> "+canonical(b),)+lines))
    out=("WEBVTT\n\n"+"\n\n".join(blocks)+"\n").encode("utf-8")
    parsed=parse(out)
    if parsed!=expected or [(i,a-offset,b-offset,lines) for i,a,b,lines in parsed]!=original:
        raise ValueError("shift roundtrip mismatch")
    return out,len(original)


def signed(value):
    if not re.fullmatch(r"[+-]?[0-9]{1,10}",value):raise argparse.ArgumentTypeError("integer milliseconds required")
    return int(value)


def main():
    p=argparse.ArgumentParser();p.add_argument("source");p.add_argument("--shift-ms",required=True,type=signed);p.add_argument("--duration-ms",type=signed)
    args=p.parse_args()
    try:out,count=shift(read_local(args.source),args.shift_ms,args.duration_ms)
    except (ValueError,UnicodeError,OSError):
        print("WebVTT shift refused; verify approved source, plain subset, offset and permitted range.",file=sys.stderr);return 2
    sys.stdout.buffer.write(out)
    print(f"Shifted {count} cues by exactly {args.shift_ms} ms; ordered IDs, times and text inverse roundtrip verified.",file=sys.stderr);return 0
if __name__=="__main__":sys.exit(main())
