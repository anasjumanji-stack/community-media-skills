"""Compare explicitly matched speech-end and caption-end timing declarations."""
import json
import re
import sys
MAX_INPUT=1_048_576
MAX_DURATION=86_400_000


def keys(pairs):
    d={}
    for k,v in pairs:
        if k in d:raise ValueError("duplicate JSON field")
        d[k]=v
    return d


def exact(o,fields):
    if not isinstance(o,dict) or set(o)!=fields:raise ValueError("invalid fields")


def integer(v,lo,hi):
    if type(v) is not int or not lo<=v<=hi:raise ValueError("invalid integer")
    return v


def ident(v):
    if not isinstance(v,str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}",v):raise ValueError("invalid opaque ID")
    return v


def evaluate(doc):
    exact(doc,{"duration_ms","max_early_ms","min_hold_ms","max_hold_ms","expected_cue_ids","matches"})
    duration=integer(doc["duration_ms"],1,MAX_DURATION)
    max_early=integer(doc["max_early_ms"],0,MAX_DURATION)
    min_hold=integer(doc["min_hold_ms"],0,MAX_DURATION)
    max_hold=integer(doc["max_hold_ms"],min_hold,MAX_DURATION)
    expected,matches=doc["expected_cue_ids"],doc["matches"]
    if not isinstance(expected,list) or not 1<=len(expected)<=2000 or not isinstance(matches,list) or len(matches)>2000:
        raise ValueError("invalid cue/match count")
    expected=[ident(i) for i in expected]
    if len(expected)!=len(set(expected)):raise ValueError("duplicate expected ID")
    expected_set=set(expected);seen=set();reports=[]
    for row in matches:
        exact(row,{"id","speech_end_ms","caption_end_ms"})
        cue=ident(row["id"])
        if cue in seen:raise ValueError("duplicate match ID")
        seen.add(cue)
        s,c=(None if row[k] is None else integer(row[k],0,duration) for k in ("speech_end_ms","caption_end_ms"))
        delta=None if s is None or c is None else c-s
        flags=[]
        if cue not in expected_set:flags.append("unexpected_cue_match")
        if s is None:flags.append("speech_end_unknown")
        if c is None:flags.append("caption_end_unknown")
        if delta is not None:
            if delta<0:
                direction="early"
                if -delta>max_early:flags.append("early_departure_exceeds_tolerance")
            else:
                direction="post_speech_hold"
                if delta<min_hold:flags.append("hold_shorter_than_minimum")
                elif delta>max_hold:flags.append("hold_longer_than_maximum")
        else:direction="unknown"
        reports.append({**row,"signed_caption_hold_ms":delta,"direction":direction,"flags":flags})
    missing=[cue for cue in expected if cue not in seen]
    flagged=sum(bool(r["flags"]) for r in reports)
    return {"expected_cue_count":len(expected),"listed_match_count":len(matches),
            "missing_cue_ids":missing,"flagged_match_count":flagged,"matches":reports,
            "review_flag":bool(missing or flagged),"actual_speech_reviewed":False,
            "subtitle_sync_verified":False,"linguistic_accuracy_verified":False}


def parse(raw):
    if len(raw)>MAX_INPUT:raise ValueError("input limit")
    try:return evaluate(json.loads(raw,object_pairs_hook=keys))
    except (OverflowError,RecursionError):raise ValueError("invalid JSON") from None


def main():
    try:r=parse(sys.stdin.buffer.read(MAX_INPUT+1))
    except (ValueError,UnicodeError):
        print("Invalid matched end-time manifest; verify exact fields, IDs and threshold bounds.",file=sys.stderr);return 2
    print(json.dumps(r,allow_nan=False,indent=2));return 3 if r["review_flag"] else 0
if __name__=="__main__":sys.exit(main())
