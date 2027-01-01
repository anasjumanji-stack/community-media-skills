#!/usr/bin/env python3
"""Read-only per-window PCM discrete-peak to unweighted-RMS ratio (crest factor)."""
import argparse,json,math,sys,wave
from pcm_io import ReviewError,open_wav,read_meta,windows,info,span,sample_values

def bound(v,lo,hi,reason):
    if type(v) not in (int,float) or not math.isfinite(v) or not lo<=v<=hi:raise ReviewError(reason)
    return float(v)
def params(window_ms,low,high,floor):
    if type(window_ms) is not int or not 250<=window_ms<=10000:raise ReviewError("invalid_window_ms")
    low=bound(low,0,60,"invalid_low_crest_threshold_db");high=bound(high,0,60,"invalid_high_crest_threshold_db")
    if high<low:raise ReviewError("high_crest_threshold_must_not_be_lower")
    floor=bound(floor,-100,-10,"invalid_rms_floor_dbfs")
    return low,high,floor
def db(v):return 20*math.log10(v) if v>0 else None

def analyze(handle,window_ms,low,high,floor):
    low,high,floor=params(window_ms,low,high,floor)
    try:
        with wave.open(handle,"rb") as source:
            ch,w,rate,frames=read_meta(source);fs=1<<(w*8-1)
            rows=[];channel_summary=[dict(channel=j+1,assessable_windows=0,unassessable_windows=0,low_flags=0,high_flags=0,minimum_crest_db=None,maximum_crest_db=None) for j in range(ch)]
            for pos,k,raw in windows(source,ch,w,rate,frames,window_ms):
                sq=[0]*ch;peak=[0]*ch
                for i,v in enumerate(sample_values(raw,w)):
                    j=i%ch;sq[j]+=v*v;peak[j]=max(peak[j],abs(v))
                window=span(pos,k,rate);reports=[]
                for j in range(ch):
                    rms=math.sqrt(sq[j]/k)/fs;pk=peak[j]/fs
                    rms_db=db(rms);peak_db=db(pk);active=rms>0 and rms_db>=floor
                    ratio=max(0.,20*math.log10(pk/rms)) if active else None
                    low_flag=active and ratio<low;high_flag=active and ratio>high
                    report=dict(channel=j+1,rms_fs=round(rms,10),peak_fs=round(pk,10),
                                rms_dbfs=None if rms_db is None else round(rms_db,6),
                                peak_dbfs=None if peak_db is None else round(peak_db,6),
                                assessable=active,crest_factor_db=None if ratio is None else round(ratio,6),
                                low_flag=low_flag,high_flag=high_flag,flag=low_flag or high_flag,
                                reason="silence_or_below_rms_floor" if not active else "below_declared_crest_minimum" if low_flag else "above_declared_crest_maximum" if high_flag else "assessable")
                    reports.append(report);s=channel_summary[j]
                    s["assessable_windows" if active else "unassessable_windows"]+=1
                    s["low_flags"]+=int(low_flag);s["high_flags"]+=int(high_flag)
                    if active:
                        d=report["crest_factor_db"]
                        s["minimum_crest_db"]=d if s["minimum_crest_db"] is None else min(d,s["minimum_crest_db"])
                        s["maximum_crest_db"]=d if s["maximum_crest_db"] is None else max(d,s["maximum_crest_db"])
                window["channels"]=reports;window["flag"]=any(x["flag"] for x in reports);rows.append(window)
    except (wave.Error,EOFError,OSError,ValueError,OverflowError) as e:raise ReviewError("invalid_or_unsupported_wave") from e
    assessed=sum(x["assessable_windows"] for x in channel_summary);flagged=sum(x["flag"] for x in rows)
    result=dict(status="review" if flagged or not assessed else "complete",analysis=info(ch,w,rate,frames,window_ms),
                thresholds=dict(minimum_crest_db=low,maximum_crest_db=high,rms_activity_floor_dbfs=floor),
                total_windows=len(rows),flagged_windows=flagged,assessable_channel_windows=assessed,
                unassessable_channel_windows=len(rows)*ch-assessed,per_channel_summary=channel_summary,windows=rows,
                reason="no_assessable_channel_windows" if not assessed else "crest_threshold_flag" if flagged else "no_declared_crest_flag",
                limits="discrete sample peak/unweighted RMS ratio; not dynamic range, LUFS, true peak, perceived dynamics, mastering, or compression diagnosis")
    return (1 if flagged or not assessed else 0),result
def review(root,relative,window_ms,low,high,floor):
    params(window_ms,low,high,floor)
    with open_wav(root,relative) as f:return analyze(f,window_ms,low,high,floor)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",required=True);p.add_argument("--wave",required=True);p.add_argument("--window-ms",required=True,type=int)
    p.add_argument("--min-crest-db",required=True,type=float);p.add_argument("--max-crest-db",required=True,type=float);p.add_argument("--rms-activity-floor-dbfs",required=True,type=float)
    a=p.parse_args()
    try:code,result=review(a.root,a.wave,a.window_ms,a.min_crest_db,a.max_crest_db,a.rms_activity_floor_dbfs)
    except ReviewError as e:code,result=2,dict(status="invalid_or_unavailable",reason=str(e))
    print(json.dumps(result,allow_nan=False,separators=(",",":")));return code
if __name__=="__main__":sys.exit(main())
