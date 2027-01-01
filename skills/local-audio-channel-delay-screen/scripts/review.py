#!/usr/bin/env python3
"""Bounded selected-segment interchannel lag screen; report candidates, never align audio."""
import argparse,json,math,sys,wave
from pcm_io import ReviewError,open_wav,read_meta,sample_values
MAX_PAIR_COMPARISONS=6_000_000
def bound(v,lo,hi,reason):
    if type(v) not in (int,float) or not math.isfinite(v) or not lo<=v<=hi:raise ReviewError(reason)
    return float(v)
def integer(v,lo,hi,reason):
    if type(v) is not int or not lo<=v<=hi:raise ReviewError(reason)
    return v
def params(start,frames,lag,floor,peak_min,margin,separation):
    start=integer(start,0,32_000_000,"invalid_start_frame")
    frames=integer(frames,512,24000,"invalid_analysis_frames")
    lag=integer(lag,1,256,"invalid_max_lag_frames")
    if frames-2*lag<128:raise ReviewError("insufficient_fixed_overlap")
    if (2*lag+1)*(frames-2*lag)>MAX_PAIR_COMPARISONS:raise ReviewError("pair_comparison_budget_exceeded")
    floor=bound(floor,-100,-10,"invalid_ac_rms_floor_dbfs")
    peak_min=bound(peak_min,0,1,"invalid_minimum_peak_absolute_correlation")
    margin=bound(margin,.0001,.5,"invalid_ambiguity_margin")
    separation=integer(separation,1,2*lag,"invalid_ambiguity_separation_frames")
    return floor,peak_min,margin
def db(v):return 20*math.log10(v) if v>0 else None
def assess(raw,width,n,maxlag,floor,peak_min,margin,separation):
    fs=1<<(width*8-1);vals=list(sample_values(raw,width));left=vals[::2];right=vals[1::2]
    # Fixed L interval [maxlag,n-maxlag), equal count for all lags; compare R[i+lag].
    x=left[maxlag:n-maxlag];k=len(x);sx=sum(x);sxx=sum(v*v for v in x);vx=k*sxx-sx*sx
    xac=math.sqrt(vx)/(k*fs) if vx>0 else 0.
    # Prefix-sum right channel for constant-time per-lag centered variance and mean.
    py=[0];py2=[0]
    for v in right:py.append(py[-1]+v);py2.append(py2[-1]+v*v)
    rows=[];computed=[]
    for lag in range(-maxlag,maxlag+1):
        start=maxlag+lag;end=start+k
        sy=py[end]-py[start];syy=py2[end]-py2[start];vy=k*syy-sy*sy
        yac=math.sqrt(vy)/(k*fs) if vy>0 else 0.
        item=dict(lag_frames=lag,paired_frames=k,left_ac_rms_dbfs=None if xac==0 else round(db(xac),6),
                  right_ac_rms_dbfs=None if yac==0 else round(db(yac),6),assessable=False,normalized_correlation=None)
        if vx<=0 or vy<=0:item["reason"]="zero_centered_variance"
        elif db(xac)<floor or db(yac)<floor:item["reason"]="one_or_both_slices_below_ac_floor"
        else:
            cov=k*sum(a*b for a,b in zip(x,right[start:end]))-sx*sy
            c=max(-1.,min(1.,cov/math.sqrt(vx*vy)))
            item.update(assessable=True,normalized_correlation=round(c,9),reason="assessable")
            computed.append((lag,c))
        rows.append(item)
    if not computed:return rows,None,[],dict(status="review",reason="no_assessable_lags",flags=["no_assessable_lags"])
    # Deterministic tie break: by absolute coefficient, then smallest absolute lag, then signed lag.
    ordered=sorted(computed,key=lambda z:(-abs(z[1]),abs(z[0]),z[0]))
    best_lag,best=ordered[0];flags=[]
    contenders=[(lg,c) for lg,c in ordered[1:] if abs(lg-best_lag)>=separation and abs(best)-abs(c)<=margin]
    if abs(best)<peak_min:flags.append("best_peak_below_declared_minimum")
    if contenders:flags.append("ambiguous_competing_lags")
    if abs(best_lag)==maxlag:flags.append("best_peak_on_search_boundary")
    best_item=dict(lag_frames=best_lag,signed_correlation=round(best,9),absolute_correlation=round(abs(best),9))
    other=[dict(lag_frames=lg,signed_correlation=round(c,9),absolute_correlation=round(abs(c),9),absolute_peak_gap=round(abs(best)-abs(c),9)) for lg,c in contenders]
    outcome=dict(status="review" if flags else "complete",reason="candidate_requires_review" if flags else "isolated_observed_peak_within_declared_search",flags=flags)
    return rows,best_item,other,outcome
def analyze(handle,start,frames,lag,floor,peak_min,margin,separation):
    floor,peak_min,margin=params(start,frames,lag,floor,peak_min,margin,separation)
    try:
        with wave.open(handle,"rb") as source:
            ch,w,rate,total=read_meta(source)
            if ch!=2:raise ReviewError("requires_exactly_two_pcm_channels")
            if start+frames>total:raise ReviewError("selected_segment_outside_wave")
            source.setpos(start);raw=source.readframes(frames)
            if len(raw)!=frames*2*w:raise ReviewError("truncated_pcm_data")
            rows,best,other,outcome=assess(raw,w,frames,lag,floor,peak_min,margin,separation)
    except (wave.Error,EOFError,OSError,ValueError,OverflowError) as e:raise ReviewError("invalid_or_unsupported_wave") from e
    for item in rows:item["lag_ms"]=round(item["lag_frames"]*1000/rate,6)
    if best is not None:best["lag_ms"]=round(best["lag_frames"]*1000/rate,6)
    for v in other:v["lag_ms"]=round(v["lag_frames"]*1000/rate,6)
    result=dict(**outcome,analysis=dict(sample_rate_hz=rate,bits_per_sample=w*8,channels=ch,total_frames=total,
                segment_start_frame=start,segment_end_frame_exclusive=start+frames,analysis_frames=frames,paired_frames_per_lag=frames-2*lag,
                max_lag_frames=lag,lag_count=2*lag+1,pair_comparisons_upper_bound=(2*lag+1)*(frames-2*lag)),
                thresholds=dict(ac_activity_floor_dbfs=floor,minimum_peak_absolute_correlation=peak_min,ambiguity_margin=margin,ambiguity_separation_frames=separation),
                convention="positive lag compares R[i+lag] with L[i]; not a correction direction or causal delay diagnosis",
                best_observed_candidate=best,competing_lag_candidates=other,lag_results=rows,
                limits="one explicit short segment, fixed equal overlap per lag, mean-centered normalized correlation; not whole-file alignment, true delay proof, phase/polarity diagnosis or repair")
    return (1 if outcome["status"]=="review" else 0),result
def review(root,relative,start,frames,lag,floor,peak_min,margin,separation):
    params(start,frames,lag,floor,peak_min,margin,separation)
    with open_wav(root,relative) as f:return analyze(f,start,frames,lag,floor,peak_min,margin,separation)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",required=True);p.add_argument("--wave",required=True)
    p.add_argument("--start-frame",required=True,type=int);p.add_argument("--analysis-frames",required=True,type=int);p.add_argument("--max-lag-frames",required=True,type=int)
    p.add_argument("--ac-activity-floor-dbfs",required=True,type=float);p.add_argument("--minimum-peak-absolute-correlation",required=True,type=float)
    p.add_argument("--ambiguity-margin",required=True,type=float);p.add_argument("--ambiguity-separation-frames",required=True,type=int)
    a=p.parse_args()
    try:code,result=review(a.root,a.wave,a.start_frame,a.analysis_frames,a.max_lag_frames,a.ac_activity_floor_dbfs,a.minimum_peak_absolute_correlation,a.ambiguity_margin,a.ambiguity_separation_frames)
    except ReviewError as e:code,result=2,dict(status="invalid_or_unavailable",reason=str(e))
    print(json.dumps(result,allow_nan=False,separators=(",",":")));return code
if __name__=="__main__":sys.exit(main())
