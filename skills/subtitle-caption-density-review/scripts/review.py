"""Offline per-segment caption occupancy and cue-onset density."""
import json
import math
import sys
MAX_INPUT=1_048_576
MAX_DURATION=86_400_000


def keys(pairs):
    d={}
    for k,v in pairs:
        if k in d: raise ValueError("duplicate field")
        d[k]=v
    return d


def exact(obj,fields):
    if not isinstance(obj,dict) or set(obj)!=fields: raise ValueError("invalid fields")


def integer(v,lo,hi):
    if type(v) is not int or not lo<=v<=hi: raise ValueError("invalid bounded integer")
    return v


def validate_ranges(rows,duration,limit,segments=False):
    if not isinstance(rows,list) or not (1 if segments else 0)<=len(rows)<=limit:
        raise ValueError("invalid range count")
    prev=-1
    for i,row in enumerate(rows,1):
        exact(row,{"index","start_ms","end_ms"})
        if integer(row["index"],1,limit)!=i: raise ValueError("index order")
        start,end=integer(row["start_ms"],0,duration),integer(row["end_ms"],1,duration)
        if end<=start or start<prev: raise ValueError("interval or order")
        prev=end if segments else start


def union_ms(intervals):
    total=0
    current=None
    for start,end in sorted(intervals):
        if current is None: current=(start,end)
        elif start<=current[1]: current=(current[0],max(current[1],end))
        else:
            total+=current[1]-current[0]
            current=(start,end)
    if current is not None: total+=current[1]-current[0]
    return total


def rapid_runs(onsets,limit,minimum):
    runs=[]
    seq=[]
    for index,t in onsets:
        if seq and t-seq[-1][1]>limit:
            if len(seq)>=minimum: runs.append(seq)
            seq=[]
        seq.append((index,t))
    if len(seq)>=minimum: runs.append(seq)
    return [{"cue_indices":[i for i,_ in seq],"start_ms":seq[0][1],"last_onset_ms":seq[-1][1],
             "max_neighbor_gap_ms":max(b[1]-a[1] for a,b in zip(seq,seq[1:]))} for seq in runs]


def evaluate(doc):
    exact(doc,{"duration_ms","segments","cues","max_occupied_fraction","rapid_onset_gap_ms","minimum_rapid_run_cues"})
    duration=integer(doc["duration_ms"],1,MAX_DURATION)
    segments,cues=doc["segments"],doc["cues"]
    validate_ranges(segments,duration,400,True)
    validate_ranges(cues,duration,2000)
    threshold=doc["max_occupied_fraction"]
    if type(threshold) not in (float,int) or not 0<=threshold<=1 or not math.isfinite(threshold):
        raise ValueError("invalid occupancy threshold")
    rapid=integer(doc["rapid_onset_gap_ms"],0,MAX_DURATION)
    minimum=integer(doc["minimum_rapid_run_cues"],2,2000)
    reports=[]
    total_occupied,total_segment=0,0
    for s in segments:
        lo,hi=s["start_ms"],s["end_ms"]
        clips=[]
        onsets=[]
        for c in cues:
            a,b=c["start_ms"],c["end_ms"]
            if lo<=a<hi: onsets.append((c["index"],a))
            if max(lo,a)<min(hi,b): clips.append((max(lo,a),min(hi,b)))
        occupied=union_ms(clips)
        fraction=occupied/(hi-lo)
        runs=rapid_runs(onsets,rapid,minimum)
        reports.append({"segment_index":s["index"],"duration_ms":hi-lo,"occupied_ms":occupied,
                        "occupied_fraction":fraction,"onset_count":len(onsets),
                        "occupancy_limit_exceeded":fraction>threshold,"rapid_runs":runs})
        total_occupied+=occupied
        total_segment+=hi-lo
    flagged=sum(r["occupancy_limit_exceeded"] or bool(r["rapid_runs"]) for r in reports)
    return {"segment_count":len(segments),"flagged_segment_count":flagged,"segments":reports,
            "reviewed_segment_total_ms":total_segment,"unreviewed_timeline_ms":duration-total_segment,
            "occupied_total_ms":total_occupied,"duration_weighted_occupied_fraction":total_occupied/total_segment,
            "actual_media_reviewed":False,"readability_verified":False,"timing_accuracy_verified":False}


def parse(raw):
    if len(raw)>MAX_INPUT: raise ValueError("input limit")
    try: return evaluate(json.loads(raw,object_pairs_hook=keys))
    except (OverflowError,RecursionError): raise ValueError("invalid JSON") from None


def main():
    try: r=parse(sys.stdin.buffer.read(MAX_INPUT+1))
    except (ValueError,UnicodeError):
        print("Invalid density manifest; verify schema, ranges and thresholds.",file=sys.stderr)
        return 2
    print(json.dumps(r,allow_nan=False,indent=2))
    return 3 if r["flagged_segment_count"] else 0


if __name__=="__main__": sys.exit(main())
