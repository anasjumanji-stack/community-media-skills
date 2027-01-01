"""Compare numeric caption intervals with deliberate cut boundaries."""
import json
import sys
MAX_INPUT=1_048_576
MAX_DURATION=86_400_000
DETAIL_LIMIT=50


def keys(pairs):
    d={}
    for k,v in pairs:
        if k in d: raise ValueError("duplicate field")
        d[k]=v
    return d


def exact(obj,fields):
    if not isinstance(obj,dict) or set(obj)!=fields: raise ValueError("invalid fields")


def integer(v,lo,hi):
    if type(v) is not int or not lo<=v<=hi: raise ValueError("invalid integer")
    return v


def evaluate(doc):
    exact(doc,{"duration_ms","boundaries","cues"})
    duration=integer(doc["duration_ms"],2,MAX_DURATION)
    cuts,cues=doc["boundaries"],doc["cues"]
    if not isinstance(cuts,list) or not 1<=len(cuts)<=500 or not isinstance(cues,list) or len(cues)>2000:
        raise ValueError("invalid list count")
    prev=0
    for i,b in enumerate(cuts,1):
        exact(b,{"index","time_ms","allow_crossing","guard_ms"})
        if integer(b["index"],1,500)!=i: raise ValueError("boundary index order")
        t=integer(b["time_ms"],1,duration-1)
        if t<=prev or type(b["allow_crossing"]) is not bool: raise ValueError("boundary order/policy")
        integer(b["guard_ms"],0,5000)
        prev=t
    prev=-1
    for i,c in enumerate(cues,1):
        exact(c,{"index","start_ms","end_ms"})
        if integer(c["index"],1,2000)!=i: raise ValueError("cue index order")
        start,end=integer(c["start_ms"],0,duration),integer(c["end_ms"],1,duration)
        if end<=start or start<prev: raise ValueError("cue interval or ordering")
        prev=start
    reports=[]
    flag_count=0
    for b in cuts:
        t,guard=b["time_ms"],b["guard_ms"]
        crossing=[]
        near=[]
        for c in cues:
            if c["start_ms"]<t<c["end_ms"]:
                crossing.append({"cue_index":c["index"],"allowed":b["allow_crossing"]})
            for edge in ("start_ms","end_ms"):
                delta=c[edge]-t
                if 0<abs(delta)<=guard:
                    near.append({"cue_index":c["index"],"edge":edge,"relative_ms":delta})
        disallowed=sum(not r["allowed"] for r in crossing)
        flag_count+=disallowed+len(near)
        reports.append({"boundary_index":b["index"],"time_ms":t,"crossing_count":len(crossing),"crossing_cues":crossing[:DETAIL_LIMIT],
                        "crossing_details_omitted":max(0,len(crossing)-DETAIL_LIMIT),
                        "disallowed_crossing_count":disallowed,"near_cut_edge_count":len(near),
                        "near_cut_edges":near[:DETAIL_LIMIT],"near_cut_details_omitted":max(0,len(near)-DETAIL_LIMIT)})
    return {"boundary_count":len(cuts),"cue_count":len(cues),"review_flag_count":flag_count,
            "boundaries":reports,"actual_video_reviewed":False,"subtitle_accuracy_verified":False}


def parse(raw):
    if len(raw)>MAX_INPUT: raise ValueError("input limit")
    try: return evaluate(json.loads(raw,object_pairs_hook=keys))
    except (OverflowError,RecursionError): raise ValueError("invalid JSON") from None


def main():
    try: r=parse(sys.stdin.buffer.read(MAX_INPUT+1))
    except (ValueError,UnicodeError):
        print("Invalid numeric boundary manifest; verify schema, order and bounds.",file=sys.stderr)
        return 2
    print(json.dumps(r,allow_nan=False,indent=2))
    return 3 if r["review_flag_count"] else 0


if __name__=="__main__": sys.exit(main())
