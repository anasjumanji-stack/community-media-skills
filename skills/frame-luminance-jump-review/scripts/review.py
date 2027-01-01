"""Screen an explicit ordered mean-luma trace; no video or medical validation."""
import json
import math
import sys

MAX_BYTES = 2 * 1024 * 1024
MAX_SAMPLES = 20000
MAX_MS = 10800000
MAX_EXAMPLES = 500

def exact(obj, keys):
    if type(obj) is not dict or set(obj) != keys:
        raise ValueError("schema")
def uniq(items):
    result={}
    for k,v in items:
        if k in result: raise ValueError("duplicate key")
        result[k]=v
    return result
def integer(v, lo, hi):
    if type(v) is not int or not lo <= v <= hi: raise ValueError("integer range")
    return v
def real(v, lo, hi):
    if type(v) not in (int,float) or not lo <= v <= hi or not math.isfinite(v):
        raise ValueError("numeric range")
    return v
def review(doc):
    exact(doc, {"duration_ms","max_sample_gap_ms","jump_threshold","reversal_window_ms","samples"})
    duration=integer(doc["duration_ms"],1,MAX_MS)
    gap=integer(doc["max_sample_gap_ms"],1,MAX_MS)
    threshold=real(doc["jump_threshold"],1,255)
    reverse=integer(doc["reversal_window_ms"],1,MAX_MS)
    arr=doc["samples"]
    if type(arr) is not list or not 2<=len(arr)<=MAX_SAMPLES: raise ValueError("sample count")
    rows=[]; previous=-1
    for row in arr:
        exact(row,{"time_ms","mean_luma"})
        t=integer(row["time_ms"],0,duration); l=real(row["mean_luma"],0,255)
        if t<=previous: raise ValueError("nonincreasing samples")
        rows.append((t,l)); previous=t
    counts={"large_steps":0,"opposite_large_steps":0,"coverage_gaps":0}
    reports={k:[] for k in counts}
    def add(kind, entry):
        counts[kind]+=1
        if len(reports[kind])<MAX_EXAMPLES: reports[kind].append(entry)
    def check_gap(start,end):
        if end-start>gap: add("coverage_gaps",{"start_ms":start,"end_ms":end,"gap_ms":end-start})
    check_gap(0, rows[0][0]); check_gap(rows[-1][0],duration)
    previous_jump=None
    for (t0,l0),(t1,l1) in zip(rows,rows[1:]):
        check_gap(t0,t1); d=l1-l0
        if abs(d)<threshold: continue
        event={"from_ms":t0,"to_ms":t1,"delta_mean_luma":d}
        add("large_steps",event)
        if previous_jump:
            last_t,last_d=previous_jump
            if t1-last_t<=reverse and d*last_d<0:
                add("opposite_large_steps",{"first_end_ms":last_t,"second_end_ms":t1})
        previous_jump=(t1,d)
    return {"status":"review" if any(counts.values()) else "no_selected_flags",
            "sample_count":len(rows),"counts":counts,"examples":reports,
            "omitted":{k:max(0,v-MAX_EXAMPLES) for k,v in counts.items()},
            "actual_video_verified":False,"medical_or_flashing_safety_certified":False,
            "manual_visual_review_required":True}
def parse(raw):
    if not 1<=len(raw)<=MAX_BYTES: raise ValueError("size")
    return review(json.loads(raw.decode("utf-8"),object_pairs_hook=uniq,
                parse_constant=lambda _: (_ for _ in ()).throw(ValueError("constant"))))
def main():
    try:
        result=parse(sys.stdin.buffer.read(MAX_BYTES+1))
    except (ValueError,TypeError,OverflowError,RecursionError,UnicodeError):
        print(json.dumps({"status":"invalid_input"})); return 2
    print(json.dumps(result,indent=2,allow_nan=False))
    return 1 if result["status"]=="review" else 0
if __name__=="__main__":sys.exit(main())
