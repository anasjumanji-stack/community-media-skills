"""Strict integer milliseconds ↔ two-digit-hour SRT timecode comparison."""
import json
import re
import sys
MAX_INPUT=1_048_576
MAX_MS=359_999_999


def keys(pairs):
    d={}
    for k,v in pairs:
        if k in d:raise ValueError("duplicate field")
        d[k]=v
    return d


def exact(o,fields):
    if not isinstance(o,dict) or set(o)!=fields:raise ValueError("invalid fields")


def encode(ms):
    if type(ms) is not int or not 0<=ms<=MAX_MS:raise ValueError("timecode range")
    hours,remaining=divmod(ms,3_600_000)
    minutes,remaining=divmod(remaining,60_000)
    seconds,milliseconds=divmod(remaining,1000)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d},{milliseconds:03d}"


def decode(code):
    if not isinstance(code,str) or not re.fullmatch(r"[0-9]{2}:[0-9]{2}:[0-9]{2},[0-9]{3}",code):
        raise ValueError("noncanonical timecode")
    hours,minute,second,milli=int(code[:2]),int(code[3:5]),int(code[6:8]),int(code[9:])
    if minute>59 or second>59:raise ValueError("timecode range")
    return hours*3_600_000+minute*60_000+second*1000+milli


def evaluate(doc):
    exact(doc,{"entries"})
    rows=doc["entries"]
    if not isinstance(rows,list) or not 1<=len(rows)<=5000:raise ValueError("invalid entry count")
    seen=set()
    reports=[]
    for item in rows:
        exact(item,{"id","milliseconds","timecode"})
        ident,ms,code=item["id"],item["milliseconds"],item["timecode"]
        if not isinstance(ident,str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}",ident) or ident in seen:
            raise ValueError("invalid/duplicate opaque ID")
        seen.add(ident)
        if type(ms) is not int or not -10**12<=ms<=10**12:raise ValueError("invalid bounded integer milliseconds")
        if not isinstance(code,str) or not re.fullmatch(r"[ -~]{1,32}",code):raise ValueError("invalid bounded timecode string")
        flags=[]
        canonical=None
        decoded=None
        if ms<0:flags.append("negative_milliseconds")
        elif ms>MAX_MS:flags.append("two_digit_hours_overflow")
        else:canonical=encode(ms)
        try:decoded=decode(code)
        except ValueError:flags.append("invalid_canonical_timecode")
        if canonical is not None and decoded is not None and canonical!=code:
            flags.append("paired_representation_mismatch")
        reports.append({"id":ident,"milliseconds":ms,"timecode":code,
                        "canonical_timecode":canonical,"decoded_milliseconds":decoded,
                        "exact_roundtrip":not flags and decode(canonical)==ms and encode(decoded)==code,
                        "flags":flags})
    return {"entry_count":len(rows),"flagged_entry_count":sum(bool(r["flags"]) for r in reports),
            "entries":reports,"actual_cues_reviewed":False,"synchronization_verified":False}


def parse(raw):
    if len(raw)>MAX_INPUT:raise ValueError("input limit")
    try:return evaluate(json.loads(raw,object_pairs_hook=keys))
    except (OverflowError,RecursionError):raise ValueError("invalid JSON") from None


def main():
    try:r=parse(sys.stdin.buffer.read(MAX_INPUT+1))
    except (ValueError,UnicodeError):
        print("Invalid timecode manifest; verify exact fields, bounds and opaque IDs.",file=sys.stderr);return 2
    print(json.dumps(r,allow_nan=False,indent=2))
    return 3 if r["flagged_entry_count"] else 0

if __name__=="__main__":sys.exit(main())
