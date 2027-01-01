"""Strict local SRT-to-WebVTT conversion with structural semantic roundtrip."""
import argparse
import os
import re
import stat
import sys

MAX_BYTES=2*1024*1024
MAX_CUES=5000
MAX_LINES=200
MAX_TEXT=10000
SRT_TIMING=re.compile(r"([0-9]{2}):([0-9]{2}):([0-9]{2}),([0-9]{3}) --> ([0-9]{2}):([0-9]{2}):([0-9]{2}),([0-9]{3})")
VTT_TIMING=re.compile(r"([0-9]{2}):([0-9]{2}):([0-9]{2})\.([0-9]{3}) --> ([0-9]{2}):([0-9]{2}):([0-9]{2})\.([0-9]{3})")


def safe_path(value):
    if not isinstance(value,str) or not re.fullmatch(r"[A-Za-z0-9_./-]{1,240}",value) or value.startswith("/"):
        raise ValueError("explicit relative SRT path required")
    parts=value.split("/")
    if any(not p or p.startswith(".") or ".." in p for p in parts) or not parts[-1].lower().endswith(".srt"):
        raise ValueError("unsafe/non-SRT path")
    return parts


def read_srt(path):
    parts=safe_path(path)
    if any(not hasattr(os,k) for k in ("O_DIRECTORY","O_NOFOLLOW","O_NONBLOCK")) or os.open not in os.supports_dir_fd:
        raise ValueError("safe relative file access unavailable")
    directory=os.open(".",os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        for component in parts[:-1]:
            child=os.open(component,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=directory)
            os.close(directory);directory=child
        fd=os.open(parts[-1],os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=directory)
        try:
            before=os.fstat(fd)
            if not stat.S_ISREG(before.st_mode) or not 1<=before.st_size<=MAX_BYTES:
                raise ValueError("invalid bounded regular SRT")
            with os.fdopen(fd,"rb",closefd=False) as fp:data=fp.read(MAX_BYTES+1)
            after=os.fstat(fd)
            if len(data)!=before.st_size or (after.st_size,after.st_mtime_ns,after.st_ctime_ns)!=(
                    before.st_size,before.st_mtime_ns,before.st_ctime_ns):
                raise ValueError("SRT changed during read")
            return data
        finally:os.close(fd)
    finally:os.close(directory)


def normal_text(raw):
    if not isinstance(raw,bytes) or not 1<=len(raw)<=MAX_BYTES:raise ValueError("input size")
    text=raw.decode("utf-8-sig")
    text=text.replace("\r\n","\n")
    if "\r" in text or "\ufeff" in text:raise ValueError("unsupported line ending or embedded BOM")
    # Permit tabs inside normal payload, but not raw control characters or invalid code points.
    if any(ord(c)<32 and c not in ("\n","\t") or 0x7f<=ord(c)<=0x9f or ord(c) in (0xfffe,0xffff) for c in text):
        raise ValueError("unsupported control character")
    return text


def groups(text):
    group=[]
    count=0
    for line in text.split("\n"):
        if line=="":
            if group:
                yield group
                group=[];count+=1
                if count>MAX_CUES:raise ValueError("cue count limit")
        else:
            if not line.strip():raise ValueError("whitespace-only line ambiguous")
            group.append(line)
            if len(group)>MAX_LINES+2:raise ValueError("cue line limit")
    if group:yield group


def milliseconds(values):
    h,m,s,ms=map(int,values)
    if m>59 or s>59:raise ValueError("invalid timing fields")
    return ((h*60+m)*60+s)*1000+ms


def parse_srt(raw):
    parsed=[];seen=set();previous=-1
    for block in groups(normal_text(raw)):
        if len(block)<3 or not re.fullmatch(r"[0-9]{1,9}",block[0]):
            raise ValueError("SRT cue ID or payload malformed")
        index=block[0]
        numeric=int(index)
        if numeric in seen:raise ValueError("duplicate SRT cue number")
        seen.add(numeric)
        timing=SRT_TIMING.fullmatch(block[1])
        if timing is None:raise ValueError("unsupported SRT timing syntax")
        start,end=milliseconds(timing.groups()[:4]),milliseconds(timing.groups()[4:])
        if start>=end or start<previous:raise ValueError("cue order or interval invalid")
        previous=start
        lines=tuple(block[2:])
        if sum(len(line) for line in lines)>MAX_TEXT or any("-->" in line or "<" in line or ">" in line for line in lines):
            raise ValueError("unsupported or oversized cue payload")
        parsed.append((index,start,end,lines))
        if len(parsed)>MAX_CUES:raise ValueError("cue count limit")
    if not parsed:raise ValueError("empty SRT")
    return parsed


def vtt_time(ms):
    h,rest=divmod(ms,3_600_000);m,rest=divmod(rest,60_000);s,r=divmod(rest,1000)
    return f"{h:02}:{m:02}:{s:02}.{r:03}"


def encode_vtt(cues):
    blocks=[]
    for ident,start,end,lines in cues:
        blocks.append("\n".join((ident,vtt_time(start)+" --> "+vtt_time(end),*lines)))
    return ("WEBVTT\n\n"+"\n\n".join(blocks)+"\n").encode("utf-8")


def parse_generated_vtt(data):
    # Deliberately parse the target syntax independently of the SRT timing regex.
    text=data.decode("utf-8")
    if not text.startswith("WEBVTT\n\n"):raise ValueError("VTT header missing")
    result=[]
    body=text[len("WEBVTT\n\n"):]
    for block in body.rstrip("\n").split("\n\n"):
        lines=block.split("\n")
        if len(lines)<3 or not re.fullmatch(r"[0-9]{1,9}",lines[0]):raise ValueError("invalid generated cue ID")
        match=VTT_TIMING.fullmatch(lines[1])
        if not match:raise ValueError("invalid generated VTT timing")
        start=milliseconds(match.groups()[:4]);end=milliseconds(match.groups()[4:])
        result.append((lines[0],start,end,tuple(lines[2:])))
    return result


def convert(raw):
    cues=parse_srt(raw)
    out=encode_vtt(cues)
    if parse_generated_vtt(out)!=cues:raise ValueError("semantic roundtrip mismatch")
    return out,len(cues)


def main():
    parser=argparse.ArgumentParser(description="Convert an authorized relative SRT to WebVTT stdout.")
    parser.add_argument("source")
    args=parser.parse_args()
    try:out,count=convert(read_srt(args.source))
    except (ValueError,UnicodeError,OSError):
        print("Conversion refused: check approved local SRT, UTF-8, strict timing, IDs and plain payload.",file=sys.stderr)
        return 2
    sys.stdout.buffer.write(out)
    print(f"Converted {count} cues; exact structural ID/timestamp/text roundtrip verified.",file=sys.stderr)
    return 0


if __name__=="__main__":sys.exit(main())
