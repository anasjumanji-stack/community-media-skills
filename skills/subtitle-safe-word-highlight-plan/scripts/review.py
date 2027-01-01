"""Check exactly-one-token activation on explicit half-open time windows."""
import json
import sys
MAX_INPUT=1_048_576
MAX_DURATION=86_400_000
MAX_WINDOWS=500
MAX_TOKENS=5000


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
    exact(doc,{"duration_ms","windows"})
    duration=integer(doc["duration_ms"],1,MAX_DURATION)
    windows=doc["windows"]
    if not isinstance(windows,list) or not 1<=len(windows)<=MAX_WINDOWS:raise ValueError("invalid window count")
    previous_end=0
    planned_total=0
    token_total=0
    reports=[]
    for i,window in enumerate(windows,1):
        exact(window,{"index","start_ms","end_ms","expected_token_count","tokens"})
        if integer(window["index"],1,MAX_WINDOWS)!=i:raise ValueError("window sequence order")
        start,end=interval(window,duration)
        if start<previous_end:raise ValueError("activation windows overlap or unordered")
        previous_end=end
        planned=integer(window["expected_token_count"],1,MAX_TOKENS)
        tokens=window["tokens"]
        if not isinstance(tokens,list):raise ValueError("invalid tokens")
        planned_total+=planned;token_total+=len(tokens)
        if max(planned_total,token_total)>MAX_TOKENS:raise ValueError("token total limit")
        seen={}
        issues=[]
        last_index=0
        events={start:0,end:0}
        for token in tokens:
            exact(token,{"index","start_ms","end_ms"})
            index=integer(token["index"],1,10**9)
            a,b=interval(token,duration)
            if index<last_index:issues.append({"flag":"token_input_order_reversal","index":index})
            last_index=index
            if index in seen:issues.append({"flag":"duplicate_token_index","index":index})
            else:seen[index]=(a,b)
            if index>planned:issues.append({"flag":"unexpected_token_index","index":index})
            if a<start or b>end:issues.append({"flag":"activation_outside_window","index":index})
            # Inspect active multiplicity inside the window while retaining the outside flag.
            lo,hi=max(start,a),min(end,b)
            if lo<hi:
                events[lo]=events.get(lo,0)+1
                events[hi]=events.get(hi,0)-1
        missing=sorted(set(range(1,planned+1))-set(seen))
        if missing:issues.append({"flag":"missing_token_indices","indices":missing})
        previous_start=None
        for index,(a,b) in sorted(seen.items()):
            if previous_start is not None and a<previous_start:issues.append({"flag":"token_timing_order_reversal","index":index})
            previous_start=a
        edges=sorted(events)
        active=0
        gap_ms=collision_ms=single_ms=0
        bad=[]
        for left,right in zip(edges,edges[1:]):
            active+=events[left]
            span=right-left
            if active==1:single_ms+=span
            else:
                gap_ms+=span if active==0 else 0
                collision_ms+=span if active>1 else 0
                if bad and bad[-1]["end_ms"]==left and bad[-1]["active_token_count"]==active:
                    bad[-1]["end_ms"]=right
                else:bad.append({"start_ms":left,"end_ms":right,"active_token_count":active})
        reports.append({"window_index":i,"expected_token_count":planned,"listed_token_count":len(tokens),
                        "exactly_one_active_ms":single_ms,"uncovered_ms":gap_ms,"collision_ms":collision_ms,
                        "activation_exceptions":bad,"index_and_containment_flags":issues,
                        "review_flag":bool(bad or issues)})
    return {"window_count":len(reports),"flagged_window_count":sum(r["review_flag"] for r in reports),
            "windows":reports,"audio_reviewed":False,"language_accuracy_verified":False,
            "recitation_verified":False,"rendered_highlight_verified":False}


def parse(raw):
    if len(raw)>MAX_INPUT:raise ValueError("input limit")
    try:return evaluate(json.loads(raw,object_pairs_hook=keys))
    except (OverflowError,RecursionError):raise ValueError("invalid JSON") from None


def main():
    try:r=parse(sys.stdin.buffer.read(MAX_INPUT+1))
    except (ValueError,UnicodeError):
        print("Invalid activation plan; verify exact fields, window order and bounds.",file=sys.stderr);return 2
    print(json.dumps(r,allow_nan=False,indent=2));return 3 if r["flagged_window_count"] else 0

if __name__=="__main__":sys.exit(main())
