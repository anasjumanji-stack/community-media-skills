"""Review explicit subtitle track endpoints within a declared display window."""
import json
import re
import sys
MAX_INPUT=65_536
MAX_DURATION=86_400_000


def keys(pairs):
    d={}
    for k,v in pairs:
        if k in d:raise ValueError("duplicate field")
        d[k]=v
    return d


def exact(o,fields):
    if not isinstance(o,dict) or set(o)!=fields:raise ValueError("invalid fields")


def integer(v,lo,hi):
    if type(v) is not int or not lo<=v<=hi:raise ValueError("invalid integer")
    return v


def evaluate(doc):
    exact(doc,{"duration_ms","allowed_window","max_leading_gap_ms","max_trailing_gap_ms","tracks"})
    duration=integer(doc["duration_ms"],1,MAX_DURATION)
    allowed=doc["allowed_window"];exact(allowed,{"start_ms","end_ms"})
    start,end=integer(allowed["start_ms"],0,duration),integer(allowed["end_ms"],1,duration)
    if end<=start:raise ValueError("invalid allowed window")
    max_lead=integer(doc["max_leading_gap_ms"],0,MAX_DURATION)
    max_tail=integer(doc["max_trailing_gap_ms"],0,MAX_DURATION)
    tracks=doc["tracks"]
    if not isinstance(tracks,list) or not 1<=len(tracks)<=200:raise ValueError("invalid track count")
    reports=[];seen=set()
    for row in tracks:
        exact(row,{"id","cue_count","first_start_ms","last_end_ms"})
        ident=row["id"]
        if not isinstance(ident,str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}",ident) or ident in seen:
            raise ValueError("invalid duplicate/opaque track ID")
        seen.add(ident)
        count=integer(row["cue_count"],0,100000)
        first,last=(None if row[k] is None else integer(row[k],0,duration) for k in ("first_start_ms","last_end_ms"))
        flags=[]
        if count==0:
            flags.append("empty_track")
            if first is not None or last is not None:flags.append("empty_track_has_endpoint_claim")
        else:
            if first is None:flags.append("first_endpoint_unknown")
            if last is None:flags.append("last_endpoint_unknown")
        if first is not None and last is not None and last<=first:flags.append("edge_span_nonpositive")
        lead=None if first is None else first-start
        tail=None if last is None else end-last
        if lead is not None:
            if lead<0:flags.append("first_start_before_allowed_window")
            elif first>=end:flags.append("first_start_at_or_after_window_end")
            elif lead>max_lead:flags.append("leading_gap_exceeds_limit")
        if tail is not None:
            if tail<0:flags.append("last_end_after_allowed_window")
            elif last<=start:flags.append("last_end_at_or_before_window_start")
            elif tail>max_tail:flags.append("trailing_gap_exceeds_limit")
        reports.append({**row,"signed_leading_gap_ms":lead,"signed_trailing_gap_ms":tail,"flags":flags})
    return {"track_count":len(tracks),"flagged_track_count":sum(bool(r["flags"]) for r in reports),
            "tracks":reports,"actual_track_inspected":False,"internal_timing_verified":False,
            "playback_verified":False,"linguistic_accuracy_verified":False}


def parse(raw):
    if len(raw)>MAX_INPUT:raise ValueError("input limit")
    try:return evaluate(json.loads(raw,object_pairs_hook=keys))
    except (RecursionError,OverflowError):raise ValueError("invalid JSON") from None


def main():
    try:r=parse(sys.stdin.buffer.read(MAX_INPUT+1))
    except (ValueError,UnicodeError):
        print("Invalid track edge manifest; verify exact fields, timing bounds and window.",file=sys.stderr);return 2
    print(json.dumps(r,allow_nan=False,indent=2));return 3 if r["flagged_track_count"] else 0
if __name__=="__main__":sys.exit(main())
