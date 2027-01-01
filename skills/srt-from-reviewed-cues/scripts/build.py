"""Generate complete SRT from explicit already-reviewed cue data; offline."""
import json
import sys
import unicodedata
MAX_BYTES=2*1024*1024
MAX_DURATION=10800000
MAX_CUES=2000
def exact(o,k):
    if type(o) is not dict or set(o)!=k: raise ValueError("schema")
def uniq(items):
    d={}
    for k,v in items:
        if k in d: raise ValueError("duplicate key")
        d[k]=v
    return d
def integer(v,lo,hi):
    if type(v) is not int or not lo<=v<=hi: raise ValueError("time bound")
    return v
def label(ms):
    h,rem=divmod(ms,3600000)
    m,rem=divmod(rem,60000)
    s,rem=divmod(rem,1000)
    return f"{h:02}:{m:02}:{s:02},{rem:03}"
def validate_line(line):
    if type(line) is not str or not 1<=len(line)<=160 or not line.strip(): raise ValueError("line")
    if ("-->" in line or "<" in line or ">" in line or
        any(unicodedata.category(c) in {"Cc","Cf","Cs","Zl","Zp"} for c in line)):
        raise ValueError("unsupported control or markup")
    return line
def build(doc):
    exact(doc,{"duration_ms","cues"})
    duration=integer(doc["duration_ms"],1,MAX_DURATION)
    cues=doc["cues"]
    if type(cues) is not list or not 1<=len(cues)<=MAX_CUES: raise ValueError("cue count")
    output=[]; previous_end=0
    for i,cue in enumerate(cues,1):
        exact(cue,{"start_ms","end_ms","lines"})
        start=integer(cue["start_ms"],0,duration);end=integer(cue["end_ms"],1,duration)
        if end<=start or start<previous_end: raise ValueError("interval")
        previous_end=end
        lines=cue["lines"]
        if type(lines) is not list or not 1<=len(lines)<=2:raise ValueError("line count")
        output.extend([str(i),f"{label(start)} --> {label(end)}",*[validate_line(x) for x in lines],""])
    return "\n".join(output)+"\n"
def parse(raw):
    if not 1<=len(raw)<=MAX_BYTES: raise ValueError("size")
    return build(json.loads(raw.decode("utf-8"),object_pairs_hook=uniq,
                     parse_constant=lambda _: (_ for _ in ()).throw(ValueError("constant"))))
def main():
    try: content=parse(sys.stdin.buffer.read(MAX_BYTES+1)).encode("utf-8",errors="strict")
    except (ValueError,TypeError,RecursionError,UnicodeError,OverflowError):
        print("Invalid reviewed cue data.",file=sys.stderr);return 2
    sys.stdout.buffer.write(content);return 0
if __name__=="__main__":sys.exit(main())
