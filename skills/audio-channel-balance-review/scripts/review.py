#!/usr/bin/env python3
"""Offline relative per-window RMS and discrete PCM peak balance, no audio edits."""
import argparse
import json
import math
import sys
import wave
from pcm_io import ReviewError,open_wav,read_meta,windows,info,span,sample_values

def bounded(v,lo,hi,label):
    if type(v) not in (int,float) or not math.isfinite(v) or not lo<=v<=hi:raise ReviewError(label)
    return float(v)

def parameters(window_ms,rms_threshold,peak_threshold,floor):
    if type(window_ms) is not int or not 250<=window_ms<=10000:raise ReviewError("invalid_window_ms")
    return (bounded(rms_threshold,.1,60,"invalid_rms_spread_threshold"),
            bounded(peak_threshold,.1,60,"invalid_peak_spread_threshold"),
            bounded(floor,-100,-10,"invalid_activity_floor_dbfs"))

def dbfs(v):
    return 20*math.log10(v) if v>0 else None

def spread(values,threshold,floor):
    high=max(values);low=min(values);active=high>0 and dbfs(high)>=floor
    if not active:
        return dict(active=False,spread_db=None,zero_channel_count=sum(v==0 for v in values),flag=False)
    if low==0:
        return dict(active=True,spread_db=None,zero_channel_count=sum(v==0 for v in values),flag=True,
                    unbounded_due_to_zero=True)
    db=20*math.log10(high/low)
    return dict(active=True,spread_db=round(db,6),zero_channel_count=0,flag=db>threshold,
                unbounded_due_to_zero=False)

def analyze(handle,window_ms,rms_threshold,peak_threshold,floor):
    rms_threshold,peak_threshold,floor=parameters(window_ms,rms_threshold,peak_threshold,floor)
    try:
        with wave.open(handle,"rb") as source:
            ch,w,rate,frames=read_meta(source,minimum_channels=2);fs=1<<(w*8-1)
            sums=[0]*ch;peaks=[0]*ch;rows=[]
            for pos,k,raw in windows(source,ch,w,rate,frames,window_ms):
                sq=[0]*ch;pk=[0]*ch
                for i,v in enumerate(sample_values(raw,w)):
                    j=i%ch;sq[j]+=v*v;pk[j]=max(pk[j],abs(v))
                for j in range(ch):sums[j]+=sq[j];peaks[j]=max(peaks[j],pk[j])
                rms=[math.sqrt(x/k)/fs for x in sq];peak=[x/fs for x in pk]
                r=span(pos,k,rate)
                r["channels"]=[dict(channel=j+1,rms_fs=round(rms[j],10),rms_dbfs=None if rms[j]==0 else round(dbfs(rms[j]),6),peak_fs=round(peak[j],10),peak_dbfs=None if peak[j]==0 else round(dbfs(peak[j]),6)) for j in range(ch)]
                r["rms_balance"]=spread(rms,rms_threshold,floor);r["peak_balance"]=spread(peak,peak_threshold,floor)
                r["flag"]=r["rms_balance"]["flag"] or r["peak_balance"]["flag"];rows.append(r)
    except (wave.Error,EOFError,OSError,ValueError,OverflowError) as e:raise ReviewError("invalid_or_unsupported_wave") from e
    rm=[math.sqrt(x/frames)/fs for x in sums];pk=[x/fs for x in peaks]
    flagged=sum(x["flag"] for x in rows);active=sum(x["rms_balance"]["active"] or x["peak_balance"]["active"] for x in rows)
    report=dict(status="review" if flagged or not active else "complete",analysis=info(ch,w,rate,frames,window_ms),
                thresholds=dict(max_rms_spread_db=rms_threshold,max_peak_spread_db=peak_threshold,activity_floor_dbfs=floor),
                total_windows=len(rows),flagged_windows=flagged,active_windows=active,
                reason="all_windows_below_activity_floor" if not active else "relative_imbalance_flagged" if flagged else "no_declared_imbalance_flag",
                aggregate=dict(rms_balance=spread(rm,rms_threshold,floor),peak_balance=spread(pk,peak_threshold,floor)),
                windows=rows,limits="relative unweighted RMS and discrete sample peak; no stereo quality, loudness, true peak, intent, or repair claim")
    return (1 if flagged or not active else 0),report

def review(root,relative,window_ms,rms_threshold,peak_threshold,floor):
    parameters(window_ms,rms_threshold,peak_threshold,floor)
    with open_wav(root,relative) as handle:return analyze(handle,window_ms,rms_threshold,peak_threshold,floor)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",required=True);p.add_argument("--wave",required=True)
    p.add_argument("--window-ms",required=True,type=int)
    p.add_argument("--max-rms-spread-db",required=True,type=float)
    p.add_argument("--max-peak-spread-db",required=True,type=float)
    p.add_argument("--activity-floor-dbfs",required=True,type=float)
    a=p.parse_args()
    try:code,result=review(a.root,a.wave,a.window_ms,a.max_rms_spread_db,a.max_peak_spread_db,a.activity_floor_dbfs)
    except ReviewError as e:code,result=2,dict(status="invalid_or_unavailable",reason=str(e))
    print(json.dumps(result,allow_nan=False,separators=(",",":")))
    return code
if __name__=="__main__":sys.exit(main())
