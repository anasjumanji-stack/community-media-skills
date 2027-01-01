#!/usr/bin/env python3
"""Read-only zero-lag normalized, mean-centered interchannel PCM correlation."""
import argparse
import json
import math
import sys
import wave
from pcm_io import ReviewError,open_wav,read_meta,windows,info,span,sample_values

def bound(v,lo,hi,reason):
    if type(v) not in (float,int) or not math.isfinite(v) or not lo<=v<=hi:raise ReviewError(reason)
    return float(v)
def parameters(window_ms,min_corr,floor):
    if type(window_ms) is not int or not 250<=window_ms<=10000:raise ReviewError("invalid_window_ms")
    return bound(min_corr,-1,1,"invalid_minimum_correlation"),bound(floor,-100,-10,"invalid_ac_activity_floor_dbfs")
def db(v):return 20*math.log10(v) if v>0 else None
def statistics(raw,width,n,fs,floor,min_corr):
    sx=sy=sxx=syy=sxy=0
    values=iter(sample_values(raw,width))
    for x,y in zip(values,values):
        sx+=x;sy+=y;sxx+=x*x;syy+=y*y;sxy+=x*y
    vx=n*sxx-sx*sx;vy=n*syy-sy*sy;cov=n*sxy-sx*sy
    xac=math.sqrt(vx)/(n*fs) if vx>0 else 0.
    yac=math.sqrt(vy)/(n*fs) if vy>0 else 0.
    item=dict(left_ac_rms_fs=round(xac,10),right_ac_rms_fs=round(yac,10),
              left_ac_rms_dbfs=None if xac==0 else round(db(xac),6),
              right_ac_rms_dbfs=None if yac==0 else round(db(yac),6),
              left_mean_fs=round(sx/(n*fs),10),right_mean_fs=round(sy/(n*fs),10),
              correlation_zero_lag=None,assessable=False,flag=False)
    if vx<=0 or vy<=0:
        item["reason"]="zero_centered_variance";return item
    if db(xac)<floor or db(yac)<floor:
        item["reason"]="one_or_both_channels_below_ac_activity_floor";return item
    corr=max(-1.,min(1.,cov/math.sqrt(vx*vy)))
    item.update(correlation_zero_lag=round(corr,8),assessable=True,flag=corr<min_corr,
                reason="below_declared_correlation_threshold" if corr<min_corr else "assessable")
    return item
def analyze(handle,window_ms,min_corr,floor):
    min_corr,floor=parameters(window_ms,min_corr,floor)
    try:
        with wave.open(handle,"rb") as source:
            ch,w,rate,frames=read_meta(source)
            if ch!=2:raise ReviewError("requires_exactly_two_pcm_channels")
            fs=1<<(w*8-1);rows=[]
            for pos,k,raw in windows(source,ch,w,rate,frames,window_ms):
                item=span(pos,k,rate);item.update(statistics(raw,w,k,fs,floor,min_corr));rows.append(item)
    except (wave.Error,EOFError,OSError,ValueError,OverflowError) as e:raise ReviewError("invalid_or_unsupported_wave") from e
    valid=[x for x in rows if x["assessable"]];flagged=sum(x["flag"] for x in valid)
    result=dict(status="review" if flagged or not valid else "complete",analysis=info(ch,w,rate,frames,window_ms),
                thresholds=dict(minimum_zero_lag_correlation=min_corr,ac_activity_floor_dbfs=floor),
                total_windows=len(rows),assessable_windows=len(valid),unassessable_windows=len(rows)-len(valid),
                flagged_windows=flagged,
                reason="no_assessable_windows" if not valid else "correlation_threshold_flag" if flagged else "no_declared_correlation_flag",
                minimum_assessable_correlation=min((x["correlation_zero_lag"] for x in valid),default=None),
                maximum_assessable_correlation=max((x["correlation_zero_lag"] for x in valid),default=None),
                windows=rows,limits="fixed zero-lag mean-centered normalized correlation; not phase, delay estimation, stereo image quality, polarity diagnosis, or mono compatibility certification")
    return (1 if flagged or not valid else 0),result
def review(root,relative,window_ms,min_corr,floor):
    parameters(window_ms,min_corr,floor)
    with open_wav(root,relative) as handle:return analyze(handle,window_ms,min_corr,floor)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",required=True);p.add_argument("--wave",required=True);p.add_argument("--window-ms",required=True,type=int)
    p.add_argument("--minimum-correlation",required=True,type=float);p.add_argument("--ac-activity-floor-dbfs",required=True,type=float);a=p.parse_args()
    try:code,r=review(a.root,a.wave,a.window_ms,a.minimum_correlation,a.ac_activity_floor_dbfs)
    except ReviewError as e:code,r=2,dict(status="invalid_or_unavailable",reason=str(e))
    print(json.dumps(r,allow_nan=False,separators=(",",":")));return code
if __name__=="__main__":sys.exit(main())
