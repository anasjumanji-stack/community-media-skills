"""Strict local plain WebVTT-to-SRT conversion with semantic roundtrip."""
import argparse
import os
import re
import stat
import sys
MAX_BYTES=2*1024*1024
MAX_CUES=5000
VTT_STAMP=re.compile(r"(?:(?P<h>[0-9]{2}):)?(?P<m>[0-9]{2}):(?P<s>[0-9]{2})\.(?P<ms>[0-9]{3})")
SRT_STAMP=re.compile(r"([0-9]{2}):([0-9]{2}):([0-9]{2}),([0-9]{3})")


def safe_path(path):
    if not isinstance(path,str) or not re.fullmatch(r"[A-Za-z0-9_./-]{1,240}",path) or path.startswith("/"):
        raise ValueError("relative WebVTT path required")
    parts=path.split("/")
    if any(not p or p.startswith(".") or ".." in p for p in parts) or not parts[-1].lower().endswith(".vtt"):
        raise ValueError("unsafe/non-VTT path")
    return parts


def read_vtt(path):
    parts=safe_path(path)
    if any(not hasattr(os,k) for k in ("O_DIRECTORY","O_NOFOLLOW","O_NONBLOCK")) or os.open not in os.supports_dir_fd:
        raise ValueError("safe relative input unavailable")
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
            with os.fdopen(fd,"rb",closefd=False) as fp:data=fp.read(MAX_BYTES+1)
            after=os.fstat(fd)
            if len(data)!=before.st_size or (after.st_size,after.st_mtime_ns,after.st_ctime_ns)!=(
                    before.st_size,before.st_mtime_ns,before.st_ctime_ns):
                raise ValueError("source changed during read")
            return data
        finally:os.close(fd)
    finally:os.close(directory)


def text(raw):
    if not isinstance(raw,bytes) or not 1<=len(raw)<=MAX_BYTES:raise ValueError("input size")
    result=raw.decode("utf-8-sig").replace("\r\n","\n")
    if "\r" in result or "\ufeff" in result or any(
        ord(c)<32 and c not in ("\t","\n") or 0x7f<=ord(c)<=0x9f or ord(c) in (0xfffe,0xffff)
        for c in result):
        raise ValueError("unsupported controls/line endings")
    return result


def blocks(body):
    group=[]
    for line in body.split("\n"):
        if line=="":
            if group:yield group;group=[]
        else:
            if not line.strip():raise ValueError("ambiguous whitespace-only line")
            group.append(line)
            if len(group)>202:raise ValueError("cue line limit")
    if group:yield group


def vtt_ms(stamp):
    m=VTT_STAMP.fullmatch(stamp)
    if not m:raise ValueError("unsupported VTT time stamp")
    h=int(m["h"] or 0);minute=int(m["m"]);sec=int(m["s"]);ms=int(m["ms"])
    if minute>59 or sec>59:raise ValueError("time component overflow")
    return ((h*60+minute)*60+sec)*1000+ms


def timing(line):
    parts=line.split(" --> ")
    if len(parts)!=2:raise ValueError("unsupported timing/settings")
    return vtt_ms(parts[0]),vtt_ms(parts[1])


def parse_vtt(raw):
    body=text(raw)
    if not body.startswith("WEBVTT\n\n"):raise ValueError("unsupported WebVTT header or metadata")
    result=[];seen=set();previous=-1;numbered=None
    for block in blocks(body[len("WEBVTT\n\n"):]):
        has_id=bool(re.fullmatch(r"[0-9]{1,9}",block[0]))
        if numbered is None:numbered=has_id
        if has_id!=numbered:raise ValueError("mixed cue-ID styles")
        if has_id:
            if len(block)<3:raise ValueError("cue text missing")
            index=block[0]
            if int(index) in seen:raise ValueError("duplicate cue ID")
            seen.add(int(index));line=block[1];payload=tuple(block[2:])
        else:
            if len(block)<2:raise ValueError("cue text missing")
            index=str(len(result)+1);line=block[0];payload=tuple(block[1:])
        start,end=timing(line)
        if start>=end or start<previous:raise ValueError("cue order or interval invalid")
        previous=start
        if len(payload)>200 or sum(len(x) for x in payload)>10000 or any(
                "-->" in x or "<" in x or ">" in x for x in payload):
            raise ValueError("unsupported cue payload")
        result.append((index,start,end,payload))
        if len(result)>MAX_CUES:raise ValueError("cue count")
    if not result:raise ValueError("empty WebVTT")
    return result,numbered


def srt_time(ms):
    h,rest=divmod(ms,3_600_000);m,rest=divmod(rest,60_000);s,v=divmod(rest,1000)
    return f"{h:02}:{m:02}:{s:02},{v:03}"


def encode_srt(cues):
    return ("\n\n".join("\n".join((index,srt_time(a)+" --> "+srt_time(b),*lines))
                         for index,a,b,lines in cues)+"\n").encode("utf-8")


def srt_ms(stamp):
    parts=SRT_STAMP.fullmatch(stamp)
    if not parts:raise ValueError("invalid generated SRT timestamp")
    h,m,s,v=map(int,parts.groups())
    if m>59 or s>59:raise ValueError("invalid generated SRT timestamp")
    return ((h*60+m)*60+s)*1000+v


def parse_generated_srt(out):
    # Separate target syntax parser; no VTT time parsing.
    result=[]
    for block in out.decode("utf-8").rstrip("\n").split("\n\n"):
        lines=block.split("\n")
        if len(lines)<3 or not re.fullmatch(r"[0-9]{1,9}",lines[0]):
            raise ValueError("invalid generated SRT structure")
        ab=lines[1].split(" --> ")
        if len(ab)!=2:raise ValueError("invalid generated timing")
        result.append((lines[0],srt_ms(ab[0]),srt_ms(ab[1]),tuple(lines[2:])))
    return result


def convert(raw):
    cues,numbered=parse_vtt(raw)
    out=encode_srt(cues)
    if parse_generated_srt(out)!=cues:raise ValueError("roundtrip mismatch")
    return out,len(cues),numbered


def main():
    p=argparse.ArgumentParser(description="Authorized local plain WebVTT to SRT stdout.")
    p.add_argument("source");args=p.parse_args()
    try:out,count,preserved=convert(read_vtt(args.source))
    except (ValueError,UnicodeError,OSError):
        print("Conversion refused; verify authorized file, plain WebVTT subset, exact timing and IDs.",file=sys.stderr)
        return 2
    sys.stdout.buffer.write(out)
    print(f"Converted {count} cues; ID policy {'preserved' if preserved else 'sequential for unnumbered'} and exact ordered timestamp/text roundtrip verified.",file=sys.stderr)
    return 0
if __name__=="__main__":sys.exit(main())
