#!/usr/bin/env python3
"""Offline moving-window PCM DC bias and exact-rail contribution review; never repair."""
import argparse
import json
import math
import sys
import wave
from pcm_io import ReviewError,open_wav,read_meta,windows,info,span,sample_values

def bound(v,lo,hi,label):
    if type(v) not in (int,float) or not math.isfinite(v) or not lo<=v<=hi:raise ReviewError(label)
    return float(v)

def parameters(window_ms,threshold,rail_fraction):
    if type(window_ms) is not int or not 250<=window_ms<=10000:raise ReviewError("invalid_window_ms")
    return (bound(threshold,0,0.5,"invalid_abs_dc_fraction"),
            bound(rail_fraction,0,1,"invalid_rail_fraction"))

def channel_report(total,posrail,negrail,rail_sum,n,fs,threshold,rail_limit,channel):
    rails=posrail+negrail;remaining=n-rails
    mean=total/(n*fs)
    rail_excluded=(total-rail_sum)/(remaining*fs) if remaining else None
    fraction=rails/n
    return dict(channel=channel,mean_sample_code=round(total/n,8),dc_mean_fs=round(mean,10),
                absolute_dc_fs=round(abs(mean),10),dc_flag=abs(mean)>threshold,
                positive_rail_samples=posrail,negative_rail_samples=negrail,exact_rail_fraction=round(fraction,10),
                rail_fraction_flag=fraction>rail_limit,
                signed_rail_count_asymmetry=posrail-negrail,
                signed_rail_sample_contribution_fs=round(rail_sum/(n*fs),10),
                nonrail_samples=remaining,nonrail_mean_fs=None if rail_excluded is None else round(rail_excluded,10),
                mean_minus_nonrail_mean_fs=None if rail_excluded is None else round(mean-rail_excluded,10),
                flag=abs(mean)>threshold or fraction>rail_limit)

def analyze(handle,window_ms,threshold,rail_fraction):
    threshold,rail_fraction=parameters(window_ms,threshold,rail_fraction)
    try:
        with wave.open(handle,"rb") as source:
            ch,w,rate,frames=read_meta(source);fs=1<<(w*8-1);lo=-fs;hi=fs-1
            sums=[0]*ch;prs=[0]*ch;nrs=[0]*ch;rail_sums=[0]*ch;rows=[]
            for pos,k,raw in windows(source,ch,w,rate,frames,window_ms):
                total=[0]*ch;pr=[0]*ch;nr=[0]*ch;rs=[0]*ch
                for i,v in enumerate(sample_values(raw,w)):
                    j=i%ch;total[j]+=v
                    if v==hi:pr[j]+=1;rs[j]+=v
                    elif v==lo:nr[j]+=1;rs[j]+=v
                for j in range(ch):sums[j]+=total[j];prs[j]+=pr[j];nrs[j]+=nr[j];rail_sums[j]+=rs[j]
                item=span(pos,k,rate)
                item["channels"]=[channel_report(total[j],pr[j],nr[j],rs[j],k,fs,threshold,rail_fraction,j+1) for j in range(ch)]
                item["flag"]=any(r["flag"] for r in item["channels"]);rows.append(item)
    except (wave.Error,EOFError,OSError,ValueError,OverflowError) as e:raise ReviewError("invalid_or_unsupported_wave") from e
    aggregate=[channel_report(sums[j],prs[j],nrs[j],rail_sums[j],frames,fs,threshold,rail_fraction,j+1) for j in range(ch)]
    flagged=sum(row["flag"] for row in rows);global_flag=any(row["flag"] for row in aggregate)
    cancellation=[]
    for j,row in enumerate(aggregate):
        if not row["dc_flag"] and any(x["channels"][j]["dc_flag"] for x in rows):
            cancellation.append(j+1)
    # 'Cancellation candidate' means local DC flags but no whole-file flag, not a physical diagnosis.
    result=dict(status="review" if flagged or global_flag else "complete",
                analysis=info(ch,w,rate,frames,window_ms),thresholds=dict(max_abs_mean_fs=threshold,max_exact_rail_fraction=rail_fraction),
                total_windows=len(rows),flagged_windows=flagged,aggregate_flag=global_flag,
                channels_with_local_dc_flag_but_no_aggregate_dc_flag=cancellation,
                aggregate_channels=aggregate,windows=rows,
                limits="arithmetic PCM sample mean and exact digital rails; no cause, actual upstream clipping, true-peak, perceptual, or correction claim")
    return (1 if flagged or global_flag else 0),result

def review(root,relative,window_ms,threshold,rail_fraction):
    parameters(window_ms,threshold,rail_fraction)
    with open_wav(root,relative) as handle:return analyze(handle,window_ms,threshold,rail_fraction)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",required=True);p.add_argument("--wave",required=True)
    p.add_argument("--window-ms",required=True,type=int)
    p.add_argument("--max-abs-mean-fs",required=True,type=float)
    p.add_argument("--max-exact-rail-fraction",required=True,type=float)
    a=p.parse_args()
    try:code,result=review(a.root,a.wave,a.window_ms,a.max_abs_mean_fs,a.max_exact_rail_fraction)
    except ReviewError as e:code,result=2,dict(status="invalid_or_unavailable",reason=str(e))
    print(json.dumps(result,allow_nan=False,separators=(",",":")))
    return code
if __name__=="__main__":sys.exit(main())
