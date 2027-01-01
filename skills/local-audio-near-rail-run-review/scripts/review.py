#!/usr/bin/env python3
"""Read-only per-channel consecutive near-rail PCM sample runs; no clipping diagnosis."""
import argparse,json,math,sys,wave
from decimal import Decimal,ROUND_CEILING
from pcm_io import ReviewError,open_wav,read_meta,sample_values
CHUNK=4096
MAX_RUNS=20000

def params(percent,minimum):
    if type(percent) not in (int,float) or not math.isfinite(percent) or not 50<=percent<=100:
        raise ReviewError("invalid_absolute_threshold_percent_fs")
    if type(minimum) is not int or not 1<=minimum<=960000:
        raise ReviewError("invalid_minimum_consecutive_samples")
    return float(percent)
def cutoff(percent,fs):
    return int((Decimal(str(percent))*Decimal(fs)/Decimal(100)).to_integral_value(rounding=ROUND_CEILING))
def interval(start,end,rate):
    n=end-start
    return dict(start_frame=start,end_frame_exclusive=end,consecutive_samples=n,
                start_seconds=round(start/rate,8),end_seconds=round(end/rate,8),duration_ms=round(n*1000/rate,6))
def analyze(handle,percent,minimum):
    percent=params(percent,minimum)
    try:
        with wave.open(handle,"rb") as source:
            ch,w,rate,frames=read_meta(source);fs=1<<(w*8-1);threshold=cutoff(percent,fs)
            starts=[None]*ch;positive=[0]*ch;negative=[0]*ch;peak=[0]*ch
            summary=[dict(channel=j+1,all_at_or_above_threshold_samples=0,total_contiguous_runs=0,
                          longest_run_samples=0,qualifying_runs=0,qualifying_run_samples=0,longest_qualifying_run_samples=0) for j in range(ch)]
            runs=[]
            def close(j,end):
                start=starts[j];starts[j]=None
                if start is None:return
                length=end-start;s=summary[j];s["total_contiguous_runs"]+=1
                s["longest_run_samples"]=max(s["longest_run_samples"],length)
                if length>=minimum:
                    if len(runs)>=MAX_RUNS:raise ReviewError("reported_run_bounds_exceeded")
                    item=interval(start,end,rate)
                    item.update(channel=j+1,peak_absolute_sample_code=peak[j],peak_absolute_fs=round(peak[j]/fs,10),
                                positive_samples=positive[j],negative_samples=negative[j])
                    runs.append(item);s["qualifying_runs"]+=1;s["qualifying_run_samples"]+=length
                    s["longest_qualifying_run_samples"]=max(s["longest_qualifying_run_samples"],length)
                positive[j]=0;negative[j]=0;peak[j]=0
            pos=0
            while pos<frames:
                k=min(CHUNK,frames-pos);raw=source.readframes(k)
                if len(raw)!=k*ch*w:raise ReviewError("truncated_pcm_data")
                for i,value in enumerate(sample_values(raw,w)):
                    j=i%ch;f=pos+i//ch;a=abs(value)
                    if a>=threshold:
                        if starts[j] is None:starts[j]=f
                        summary[j]["all_at_or_above_threshold_samples"]+=1
                        if value>0:positive[j]+=1
                        else:negative[j]+=1
                        peak[j]=max(peak[j],a)
                    elif starts[j] is not None:close(j,f)
                pos+=k
            for j in range(ch):
                if starts[j] is not None:close(j,frames)
    except (wave.Error,EOFError,OSError,ValueError,OverflowError) as e:raise ReviewError("invalid_or_unsupported_wave") from e
    for s in summary:
        s.update(total_at_or_above_threshold_ms=round(s["all_at_or_above_threshold_samples"]*1000/rate,6),
                 qualifying_total_ms=round(s["qualifying_run_samples"]*1000/rate,6),
                 longest_run_ms=round(s["longest_run_samples"]*1000/rate,6),
                 longest_qualifying_run_ms=round(s["longest_qualifying_run_samples"]*1000/rate,6))
    runs.sort(key=lambda x:(x["start_frame"],x["channel"],x["end_frame_exclusive"]))
    report=dict(status="review" if runs else "complete",analysis=dict(channels=ch,bits_per_sample=w*8,sample_rate_hz=rate,frames=frames,duration_seconds=round(frames/rate,6)),
                threshold_percent_full_scale=percent,minimum_absolute_sample_code=threshold,full_scale_code=fs,
                minimum_consecutive_samples=minimum,qualifying_run_count=len(runs),
                maximum_run_samples_across_channels=max(s["longest_run_samples"] for s in summary),
                maximum_run_ms_across_channels=round(max(s["longest_run_samples"] for s in summary)*1000/rate,6),
                per_channel_summary=summary,runs=runs,
                limits="consecutive absolute PCM code threshold; mixed polarity allowed; not exact-rail counts only, true peak, upstream clipping or audibility diagnosis")
    return (1 if runs else 0),report
def review(root,relative,percent,minimum):
    params(percent,minimum)
    with open_wav(root,relative) as f:return analyze(f,percent,minimum)
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--root",required=True);p.add_argument("--wave",required=True)
    p.add_argument("--absolute-threshold-percent-fs",required=True,type=float);p.add_argument("--min-consecutive-samples",required=True,type=int)
    a=p.parse_args()
    try:code,result=review(a.root,a.wave,a.absolute_threshold_percent_fs,a.min_consecutive_samples)
    except ReviewError as e:code,result=2,dict(status="invalid_or_unavailable",reason=str(e))
    print(json.dumps(result,allow_nan=False,separators=(",",":")));return code
if __name__=="__main__":sys.exit(main())
