#!/usr/bin/env python3
"""Read one local PCM WAV; find windowed peak-onset events using hysteresis and spacing."""
import argparse
import json
import math
import sys
import wave
from pcm_io import ReviewError,open_wav,read_meta,windows,info,span,sample_values

def bound(value,lo,hi,reason):
    if type(value) not in (int,float) or not math.isfinite(value) or not lo<=value<=hi:raise ReviewError(reason)
    return float(value)

def parameters(window_ms,high,low,spacing_ms):
    if type(window_ms) is not int or not 5<=window_ms<=100:raise ReviewError("invalid_window_ms")
    high=bound(high,-80,0,"invalid_high_threshold_dbfs")
    low=bound(low,-100,-1,"invalid_low_threshold_dbfs")
    if high-low<.5:raise ReviewError("high_threshold_must_exceed_low_by_point_five_db")
    if type(spacing_ms) is not int or not window_ms<=spacing_ms<=10000:raise ReviewError("invalid_min_spacing_ms")
    return high,low

def db(v):return 20*math.log10(v) if v>0 else None

def analyze(handle,window_ms,high,low,spacing_ms):
    high,low=parameters(window_ms,high,low,spacing_ms)
    high_amp=10**(high/20);low_amp=10**(low/20)
    try:
        with wave.open(handle,"rb") as source:
            ch,w,rate,frames=read_meta(source);fs=1<<(w*8-1)
            armed=True;last=None;events=[];suppressed=[];quiet_windows=0;window_count=0
            for pos,k,raw in windows(source,ch,w,rate,frames,window_ms):
                peak=[0]*ch;peak_idx=[None]*ch
                for i,v in enumerate(sample_values(raw,w)):
                    j=i%ch;av=abs(v)
                    if av>peak[j]:peak[j]=av;peak_idx[j]=i//ch
                window_count+=1;maximum=max(peak)/fs
                if maximum<=low_amp:
                    armed=True;quiet_windows+=1
                if armed and maximum>=high_amp:
                    armed=False
                    p=span(pos,k,rate)
                    strongest=next(j for j,v in enumerate(peak) if v==max(peak))
                    p.update(estimated_onset_frame=pos,estimated_onset_seconds=round(pos/rate,6),
                             strongest_channel=strongest+1,peak_fs=round(maximum,10),
                             peak_dbfs=round(db(maximum),6),
                             peak_frame_in_window=peak_idx[strongest],
                             note="window start estimate, not sample-accurate onset")
                    if last is None or (pos-last)*1000>=spacing_ms*rate:
                        p["spacing_since_previous_accepted_ms"]=None if last is None else round((pos-last)*1000/rate,6)
                        events.append(p);last=pos
                    else:
                        p["spacing_since_previous_accepted_ms"]=round((pos-last)*1000/rate,6)
                        suppressed.append(p)
    except (wave.Error,EOFError,OSError,ValueError,OverflowError) as e:raise ReviewError("invalid_or_unsupported_wave") from e
    intervals=[x["spacing_since_previous_accepted_ms"] for x in events[1:]]
    result=dict(status="complete",analysis=info(ch,w,rate,frames,window_ms),
                thresholds=dict(high_peak_dbfs=high,low_rearm_peak_dbfs=low,min_accepted_spacing_ms=spacing_ms),
                analyzed_windows=window_count,rearm_eligible_windows=quiet_windows,
                accepted_event_count=len(events),suppressed_crossing_count=len(suppressed),
                accepted_events=events,suppressed_crossings=suppressed,
                interval_summary=dict(count=len(intervals),minimum_ms=min(intervals) if intervals else None,
                                      maximum_ms=max(intervals) if intervals else None),
                reason="no_high_threshold_crossings" if not events else "windowed_peak_onset_events_reported",
                limits="nonoverlapping sample-peak windows; strongest channel; window-start timing estimate, not beat/syllable/transient detector or audio quality")
    return 0,result

def review(root,relative,window_ms,high,low,spacing_ms):
    parameters(window_ms,high,low,spacing_ms)
    with open_wav(root,relative) as handle:return analyze(handle,window_ms,high,low,spacing_ms)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",required=True);p.add_argument("--wave",required=True);p.add_argument("--window-ms",required=True,type=int)
    p.add_argument("--high-peak-dbfs",required=True,type=float);p.add_argument("--low-rearm-peak-dbfs",required=True,type=float)
    p.add_argument("--min-spacing-ms",required=True,type=int);a=p.parse_args()
    try:code,r=review(a.root,a.wave,a.window_ms,a.high_peak_dbfs,a.low_rearm_peak_dbfs,a.min_spacing_ms)
    except ReviewError as e:code,r=2,dict(status="invalid_or_unavailable",reason=str(e))
    print(json.dumps(r,allow_nan=False,separators=(",",":")));return code
if __name__=="__main__":sys.exit(main())
