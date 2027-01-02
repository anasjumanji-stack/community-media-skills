"""Review supplied image-plane subject and background landmarks under a translation model."""
import json
import math
import statistics
import sys

MAX_BYTES=262144


def unique(pairs):
    result={}
    for k,v in pairs:
        if k in result:
            raise ValueError("duplicate key")
        result[k]=v
    return result


def number(v,lo,hi):
    if type(v) not in (int,float) or not math.isfinite(v) or not lo<=v<=hi:
        raise ValueError("invalid number")
    return float(v)


def integer(v,lo,hi):
    if type(v) is not int or not lo<=v<=hi:
        raise ValueError("invalid integer")
    return v


def point(v,w,h):
    if type(v) is not list or len(v)!=2:
        raise ValueError("invalid point")
    return number(v[0],0,w-1),number(v[1],0,h-1)


def subject(v,mode,w,h):
    if mode=="point":
        return point(v,w,h)
    if type(v) is not list or len(v)!=4:
        raise ValueError("invalid bbox")
    x0,y0,x1,y1=number(v[0],0,w),number(v[1],0,h),number(v[2],0,w),number(v[3],0,h)
    if x1<=x0 or y1<=y0:
        raise ValueError("empty bbox")
    return (x0+x1)/2,(y0+y1)/2


def subtract(a,b):
    return a[0]-b[0],a[1]-b[1]


def unknown(reason,index):
    return {"status":"UNKNOWN","reason":reason,"frame_index":index,"visual_approval":False}


def review(raw):
    if not 0<len(raw)<=MAX_BYTES:
        raise ValueError("input size")
    d=json.loads(raw.decode("utf-8"),object_pairs_hook=unique)
    if type(d) is not dict or set(d)!={"width","height","subject_mode","anchor_tolerance_px","motion_threshold_px","frames"}:
        raise ValueError("invalid fields")
    w,h=integer(d["width"],2,8192),integer(d["height"],2,8192)
    mode=d["subject_mode"]
    if mode not in ("point","bbox"):
        raise ValueError("invalid mode")
    tol=number(d["anchor_tolerance_px"],0,20)
    threshold=number(d["motion_threshold_px"],0.001,8192)
    frames=d["frames"]
    if type(frames) is not list or not 2<=len(frames)<=240:
        raise ValueError("frame count")
    observed=[]
    previous_index,previous_time=-1,-1
    for row in frames:
        if type(row) is not dict or set(row)!={"index","time_ms","subject","anchors"}:
            raise ValueError("frame fields")
        i=integer(row["index"],0,10**8);t=integer(row["time_ms"],0,10**9)
        if i<=previous_index or t<=previous_time:
            raise ValueError("frame or time order")
        previous_index,previous_time=i,t
        s=None if row["subject"] is None else subject(row["subject"],mode,w,h)
        a=row["anchors"]
        if a is not None:
            if type(a) is not dict or len(a)>16 or any(not k or len(k)>64 for k in a):
                raise ValueError("invalid anchor mapping")
            a={k:point(v,w,h) for k,v in a.items()}
        observed.append((i,t,s,a))
    first_i,_,s0,a0=observed[0]
    if s0 is None or a0 is None or len(a0)<2:
        return unknown("missing_subject_or_anchors",first_i)
    # A redundant near-coincident group is too weak for a translation-consistency check.
    minimum_sep=max(2.0,4*tol)
    if any(math.dist(a,b)<minimum_sep for j,a in enumerate(a0.values()) for b in list(a0.values())[j+1:]):
        return unknown("anchors_not_well_separated",first_i)
    output=[]
    for i,t,s,a in observed:
        if s is None or a is None or len(a)<2:
            return unknown("missing_subject_or_anchors",i)
        if set(a)!=set(a0):
            return unknown("anchor_ids_mismatch",i)
        offsets=[subtract(a[k],a0[k]) for k in sorted(a0)]
        dx=statistics.median(v[0] for v in offsets)
        dy=statistics.median(v[1] for v in offsets)
        residual=max(math.dist(v,(dx,dy)) for v in offsets)
        if residual>tol:
            return unknown("anchors_inconsistent_with_translation",i)
        relative=subtract(subtract(s,s0),(dx,dy))
        output.append({"index":i,"time_ms":t,"anchor_translation":[dx,dy],
                       "max_anchor_residual_px":residual,"compensated_subject_displacement":list(relative),
                       "displacement_px":math.hypot(*relative)})
    maximum=max(row["displacement_px"] for row in output)
    path=sum(math.dist(a["compensated_subject_displacement"],b["compensated_subject_displacement"]) for a,b in zip(output,output[1:]))
    status="RELATIVE_DISPLACEMENT_AT_OR_ABOVE_THRESHOLD" if maximum>=threshold else "RELATIVE_DISPLACEMENT_BELOW_THRESHOLD"
    return {"status":status,"model":"translation_only_supplied_observations","frame_count":len(output),
            "anchor_count":len(a0),"max_relative_displacement_px":maximum,
            "sampled_relative_path_px":path,"threshold_px":threshold,"frames":output,"visual_approval":False}


def main():
    try:
        result=review(sys.stdin.buffer.read(MAX_BYTES+1))
    except (ValueError,TypeError,OverflowError,UnicodeError,RecursionError):
        print('{"status":"INVALID_INPUT","visual_approval":false}')
        return 2
    print(json.dumps(result))
    return 1 if result["status"]=="UNKNOWN" else 0


if __name__=="__main__":
    sys.exit(main())
