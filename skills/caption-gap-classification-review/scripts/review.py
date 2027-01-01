"""Check explicit classification partition over complement of caption intervals."""
import json
import sys
MAX_INPUT=1_048_576
MAX_DURATION=86_400_000
TAGS=("speech","intended_pause","transition","unknown")
STATUSES=("reviewed","pending","unknown")


def keys(items):
    d={}
    for k,v in items:
        if k in d:raise ValueError("duplicate JSON field")
        d[k]=v
    return d


def exact(o,fields):
    if not isinstance(o,dict) or set(o)!=fields:raise ValueError("invalid fields")


def integer(v,lo,hi):
    if type(v) is not int or not lo<=v<=hi:raise ValueError("invalid integer")
    return v


def interval(row,duration):
    a,b=integer(row["start_ms"],0,duration),integer(row["end_ms"],1,duration)
    if a>=b:raise ValueError("nonpositive interval")
    return a,b


def evaluate(doc):
    exact(doc,{"duration_ms","caption_cues","classifications"})
    duration=integer(doc["duration_ms"],1,MAX_DURATION)
    cues,classes=doc["caption_cues"],doc["classifications"]
    if not isinstance(cues,list) or len(cues)>2000 or not isinstance(classes,list) or len(classes)>2000:
        raise ValueError("invalid list limits")
    events={0:[0,0],duration:[0,0]}
    for rows,slot in ((cues,0),(classes,1)):
        previous=-1
        for row in rows:
            exact(row,{"start_ms","end_ms"} if slot==0 else {"start_ms","end_ms","tag","review_status"})
            a,b=interval(row,duration)
            if a<previous:raise ValueError("interval order")
            previous=a
            if slot==1 and (row["tag"] not in TAGS or row["review_status"] not in STATUSES):
                raise ValueError("invalid classification declaration")
            events.setdefault(a,[0,0])[slot]+=1
            events.setdefault(b,[0,0])[slot]-=1
    edges=sorted(events)
    cap=labels=0
    caption_free=missing=overlap=on_caption=0
    errors=[]
    for left,right in zip(edges,edges[1:]):
        dc,dl=events[left]
        cap+=dc;labels+=dl
        span=right-left
        problem=None
        if cap:
            if labels:
                on_caption+=span;problem="classification_on_caption"
        else:
            caption_free+=span
            if not labels:missing+=span;problem="unclassified_gap"
            elif labels>1:overlap+=span;problem="overlapping_gap_classifications"
        if problem:
            if errors and errors[-1]["flag"]==problem and errors[-1]["end_ms"]==left and errors[-1]["classification_count"]==labels:
                errors[-1]["end_ms"]=right
            else:errors.append({"flag":problem,"start_ms":left,"end_ms":right,"classification_count":labels})
    followups=[]
    declared_ms_by_tag={tag:0 for tag in TAGS}
    for row in classes:
        tag,status=row["tag"],row["review_status"]
        declared_ms_by_tag[tag]+=row["end_ms"]-row["start_ms"]
        flags=[]
        if tag=="unknown":flags.append("unknown_gap_meaning")
        if status!="reviewed":flags.append("manual_review_not_declared_complete")
        if tag=="speech":flags.append("speech_gap_requires_review")
        if flags:followups.append({**row,"flags":flags})
    complete=not (missing or overlap or on_caption)
    return {"caption_free_ms":caption_free,"unclassified_gap_ms":missing,
            "overlapping_gap_classification_ms":overlap,"classification_on_caption_ms":on_caption,
            "partition_complete":complete,"partition_flags":errors,
            "declared_tag_durations_ms_not_deduplicated":declared_ms_by_tag,
            "classification_followups":followups,"review_flag":not complete or bool(followups),
            "audio_reviewed":False,"classification_truth_verified":False,"caption_accuracy_verified":False}


def parse(raw):
    if len(raw)>MAX_INPUT:raise ValueError("input limit")
    try:return evaluate(json.loads(raw,object_pairs_hook=keys))
    except (OverflowError,RecursionError):raise ValueError("invalid JSON") from None


def main():
    try:r=parse(sys.stdin.buffer.read(MAX_INPUT+1))
    except (ValueError,UnicodeError):
        print("Invalid classification manifest; verify sorted intervals, tags and review status.",file=sys.stderr);return 2
    print(json.dumps(r,allow_nan=False,indent=2));return 3 if r["review_flag"] else 0

if __name__=="__main__":sys.exit(main())
