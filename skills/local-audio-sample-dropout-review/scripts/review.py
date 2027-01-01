#!/usr/bin/env python3
"""Read-only exact digital-zero run diagnostic with explicit intentional-silence declarations."""
import argparse,json,sys,wave
from pcm_io import ReviewError,open_wav,read_meta,sample_values

MAX_DECLARATIONS=128
MAX_REPORTED_RUNS=20000
CHUNK=4096

def params(min_ms,declarations,no_declared):
    if type(min_ms) is not int or not 1<=min_ms<=60000:raise ReviewError("invalid_minimum_zero_run_ms")
    if type(no_declared) is not bool or not isinstance(declarations,(tuple,list)) or len(declarations)>MAX_DECLARATIONS:
        raise ReviewError("invalid_silence_declaration")
    if no_declared==bool(declarations):
        raise ReviewError("declare_intentional_silence_intervals_or_explicit_none")

def parse_declaration(value):
    try:
        parts=value.split(":")
        if len(parts)!=3 or not all(x.isascii() and x.isdigit() for x in parts):raise ValueError
        # Bound integer token width before int conversion.
        if any(len(x)>10 for x in parts):raise ValueError
        return tuple(int(x) for x in parts)
    except (ValueError,AttributeError) as e:raise argparse.ArgumentTypeError("expected CHANNEL:START_FRAME:END_FRAME_EXCLUSIVE") from e

def normalize_declarations(declarations,ch,frames):
    by=[[] for _ in range(ch)]
    for d in declarations:
        if not isinstance(d,(tuple,list)) or len(d)!=3 or any(type(x) is not int for x in d):raise ReviewError("invalid_silence_interval")
        channel,start,end=d
        if not 0<=channel<=ch or not 0<=start<end<=frames:raise ReviewError("silence_interval_out_of_bounds")
        for j in range(ch) if channel==0 else [channel-1]:by[j].append((start,end))
    for j,seq in enumerate(by):
        merged=[]
        for a,b in sorted(seq):
            if merged and a<=merged[-1][1]:merged[-1]=(merged[-1][0],max(merged[-1][1],b))
            else:merged.append((a,b))
        by[j]=merged
    return by

def subtract(start,end,declared):
    """Return uncovered subintervals of a half-open exact-zero run."""
    left=start;uncovered=[]
    for a,b in declared:
        if b<=left:continue
        if a>=end:break
        if a>left:uncovered.append((left,min(a,end)))
        left=max(left,b)
        if left>=end:break
    if left<end:uncovered.append((left,end))
    return uncovered

def interval(a,b,rate):return dict(start_frame=a,end_frame_exclusive=b,frames=b-a,start_seconds=round(a/rate,8),end_seconds=round(b/rate,8),duration_ms=round((b-a)*1000/rate,6))

def analyze(handle,min_ms,declarations,no_declared):
    params(min_ms,declarations,no_declared)
    try:
        with wave.open(handle,"rb") as source:
            ch,w,rate,frames=read_meta(source);declared=normalize_declarations(declarations,ch,frames)
            starts=[None]*ch;counts=[0]*ch;reported=[];flagged_count=0;uncovered_count=0
            channel_summary=[dict(channel=j+1,total_exact_zero_samples=0,qualifying_zero_runs=0,flagged_runs=0,undeclared_qualifying_subruns=0) for j in range(ch)]
            def close_run(j,end):
                nonlocal flagged_count,uncovered_count
                a=starts[j];starts[j]=None
                if a is None or (end-a)*1000<min_ms*rate:return
                uncovered=subtract(a,end,declared[j]);qual=[(x,y) for x,y in uncovered if (y-x)*1000>=min_ms*rate]
                flag=bool(qual);covered=(end-a)-sum(y-x for x,y in uncovered)
                if len(reported)>=MAX_REPORTED_RUNS or uncovered_count+len(qual)>MAX_REPORTED_RUNS:
                    raise ReviewError("reported_run_bounds_exceeded")
                item=interval(a,end,rate);item.update(channel=j+1,flag=flag,
                      coverage="fully_declared" if covered==end-a else "partially_declared" if covered else "undeclared",
                      declared_covered_frames=covered,
                      undeclared_qualifying_subruns=[interval(x,y,rate) for x,y in qual])
                reported.append(item);s=channel_summary[j];s["qualifying_zero_runs"]+=1
                if flag:s["flagged_runs"]+=1;flagged_count+=1
                s["undeclared_qualifying_subruns"]+=len(qual);uncovered_count+=len(qual)
            pos=0
            while pos<frames:
                k=min(CHUNK,frames-pos);raw=source.readframes(k)
                if len(raw)!=k*ch*w:raise ReviewError("truncated_pcm_data")
                for i,v in enumerate(sample_values(raw,w)):
                    j=i%ch;frame=pos+i//ch
                    if v==0:
                        counts[j]+=1
                        if starts[j] is None:starts[j]=frame
                    elif starts[j] is not None:close_run(j,frame)
                pos+=k
            for j in range(ch):
                if starts[j] is not None:close_run(j,frames)
                channel_summary[j]["total_exact_zero_samples"]=counts[j]
    except (wave.Error,EOFError,OSError,ValueError,OverflowError) as e:raise ReviewError("invalid_or_unsupported_wave") from e
    reported.sort(key=lambda v:(v["start_frame"],v["channel"],v["end_frame_exclusive"]))
    result=dict(status="review" if flagged_count else "complete",analysis=dict(channels=ch,bits_per_sample=w*8,sample_rate_hz=rate,frames=frames,duration_seconds=round(frames/rate,6)),
                minimum_zero_run_ms=min_ms,no_intentional_silence_declared=no_declared,
                declared_silence_intervals=[dict(channel=j+1,intervals=[interval(a,b,rate) for a,b in seq]) for j,seq in enumerate(declared)],
                qualifying_zero_runs=len(reported),flagged_zero_runs=flagged_count,undeclared_qualifying_subruns=uncovered_count,
                per_channel_summary=channel_summary,runs=reported,
                limits="exact PCM digital-zero runs only; declarations are supplied intent, not verification; cannot identify actual dropout, quiet analog gaps, audibility, or cause")
    return (1 if flagged_count else 0),result

def review(root,relative,min_ms,declarations=(),no_declared=False):
    params(min_ms,declarations,no_declared)
    with open_wav(root,relative) as f:return analyze(f,min_ms,declarations,no_declared)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",required=True);p.add_argument("--wave",required=True);p.add_argument("--min-zero-run-ms",required=True,type=int)
    g=p.add_mutually_exclusive_group(required=True)
    g.add_argument("--intentional-silence",action="append",type=parse_declaration,default=[])
    g.add_argument("--no-intentional-silence-declared",action="store_true")
    a=p.parse_args()
    try:code,result=review(a.root,a.wave,a.min_zero_run_ms,a.intentional_silence,a.no_intentional_silence_declared)
    except ReviewError as e:code,result=2,dict(status="invalid_or_unavailable",reason=str(e))
    print(json.dumps(result,allow_nan=False,separators=(",",":")));return code
if __name__=="__main__":sys.exit(main())
