#!/usr/bin/env python3
"""Coarse per-channel threshold-crossing rise/fall estimates inside one local PCM cue."""
import argparse,json,math,sys,wave
from pcm_io import ReviewError,open_wav,read_meta,windows,span,sample_values

def bound(v,lo,hi,reason):
    if type(v) not in (int,float) or not math.isfinite(v) or not lo<=v<=hi:raise ReviewError(reason)
    return float(v)
def params(start,end,window_ms,low,high):
    if type(start) is not int or type(end) is not int or not 0<=start<end<=32_000_000:raise ReviewError("invalid_cue_frame_span")
    if type(window_ms) is not int or not 10<=window_ms<=500:raise ReviewError("invalid_window_ms")
    low=bound(low,-100,-.5,"invalid_low_rms_threshold_dbfs");high=bound(high,-99,0,"invalid_high_rms_threshold_dbfs")
    if high-low<.5:raise ReviewError("ordered_thresholds_need_half_db_separation")
    return low,high

def crossings(positions,levels,rate,low,high):
    """First complete low->high and high->low threshold sequences in sampled RMS levels."""
    rise_start=None;fall_start=None;rise=None;fall=None
    # A cue beginning inside/above a threshold has no witnessed upward crossing.
    previous=None
    for pos,raw in zip(positions,levels):
        v=float("-inf") if raw is None else raw
        if previous is not None:
            if rise is None:
                if previous<low and v>=low:rise_start=pos
                if rise_start is not None and v<low:rise_start=None
                if rise_start is not None and previous<high and v>=high:
                    rise=(rise_start,pos);rise_start=None
            if fall is None:
                if previous>=high and v<high:fall_start=pos
                if fall_start is not None and v>=high:fall_start=None
                if fall_start is not None and previous>low and v<=low:
                    fall=(fall_start,pos);fall_start=None
        previous=v
    def result(value,start,kind):
        if value is None:
            return dict(available=False,start_frame=None,end_frame=None,duration_ms=None,
                        reason="first_crossing_seen_but_completion_missing" if start is not None else "complete_threshold_crossing_sequence_not_observed")
        a,b=value
        return dict(available=True,start_frame=a,end_frame=b,start_seconds=round(a/rate,8),end_seconds=round(b/rate,8),
                    duration_ms=round((b-a)*1000/rate,6),same_window_resolution=a==b,
                    reason="window_start_estimate_not_sample_accurate")
    return dict(rise=result(rise,rise_start,"rise"),fall=result(fall,fall_start,"fall"))

def analyze(handle,start,end,window_ms,low,high):
    low,high=params(start,end,window_ms,low,high)
    try:
        with wave.open(handle,"rb") as source:
            ch,w,rate,total=read_meta(source)
            if end>total or end-start>rate*120:raise ReviewError("cue_outside_wave_or_duration_bound")
            n=end-start;fs=1<<(w*8-1);source.setpos(start)
            rows=[];positions=[];series=[[] for _ in range(ch)]
            for pos,k,raw in windows(source,ch,w,rate,n,window_ms):
                sq=[0]*ch
                for i,v in enumerate(sample_values(raw,w)):sq[i%ch]+=v*v
                rms=[math.sqrt(x/k)/fs for x in sq]
                levels=[20*math.log10(v) if v>0 else None for v in rms]
                item=span(start+pos,k,rate);item["channels"]=[dict(channel=j+1,rms_dbfs=None if d is None else round(d,6),rms_fs=round(rms[j],10)) for j,d in enumerate(levels)]
                rows.append(item);positions.append(start+pos)
                for j,d in enumerate(levels):series[j].append(d)
    except (wave.Error,EOFError,OSError,ValueError,OverflowError) as e:raise ReviewError("invalid_or_unsupported_wave") from e
    ch_results=[dict(channel=j+1,**crossings(positions,series[j],rate,low,high)) for j in range(ch)]
    missing=sum(not x["rise"]["available"] or not x["fall"]["available"] for x in ch_results)
    result=dict(status="review" if missing else "complete",
                analysis=dict(channels=ch,bits_per_sample=w*8,sample_rate_hz=rate,total_frames=total,cue_start_frame=start,cue_end_frame_exclusive=end,
                              cue_duration_seconds=round(n/rate,8),window_ms_requested=window_ms,window_frames=(rate*window_ms+500)//1000,window_count=len(rows)),
                thresholds=dict(low_rms_dbfs=low,high_rms_dbfs=high),
                channels_with_missing_rise_or_fall=missing,channel_results=ch_results,windows=rows,
                limits="first complete low-up to high-up and high-down to low-down RMS window crossing sequences; not sample-accurate ADSR, transient, beat, speech, psychoacoustics or production-quality measurement")
    return (1 if missing else 0),result
def review(root,relative,start,end,window_ms,low,high):
    params(start,end,window_ms,low,high)
    with open_wav(root,relative) as f:return analyze(f,start,end,window_ms,low,high)
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--root",required=True);p.add_argument("--wave",required=True)
    p.add_argument("--cue-start-frame",required=True,type=int);p.add_argument("--cue-end-frame-exclusive",required=True,type=int)
    p.add_argument("--window-ms",required=True,type=int);p.add_argument("--low-rms-dbfs",required=True,type=float);p.add_argument("--high-rms-dbfs",required=True,type=float)
    a=p.parse_args()
    try:code,res=review(a.root,a.wave,a.cue_start_frame,a.cue_end_frame_exclusive,a.window_ms,a.low_rms_dbfs,a.high_rms_dbfs)
    except ReviewError as e:code,res=2,dict(status="invalid_or_unavailable",reason=str(e))
    print(json.dumps(res,allow_nan=False,separators=(",",":")));return code
if __name__=="__main__":sys.exit(main())
