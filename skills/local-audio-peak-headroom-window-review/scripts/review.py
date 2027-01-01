#!/usr/bin/env python3
"""Read-only PCM per-channel/window discrete peak headroom relative to declared target."""
import argparse,json,math,sys,wave
from pcm_io import ReviewError,open_wav,read_meta,windows,info,span,sample_values

def bound(v,lo,hi,reason):
    if type(v) not in (int,float) or not math.isfinite(v) or not lo<=v<=hi:raise ReviewError(reason)
    return float(v)
def params(window_ms,target,margin):
    if type(window_ms) is not int or not 250<=window_ms<=10000:raise ReviewError("invalid_window_ms")
    return bound(target,-80,0,"invalid_target_peak_dbfs"),bound(margin,0,60,"invalid_minimum_headroom_db")
def analyze(handle,window_ms,target,margin):
    target,margin=params(window_ms,target,margin)
    try:
        with wave.open(handle,"rb") as source:
            ch,w,rate,frames=read_meta(source);fs=1<<(w*8-1)
            rows=[];summary=[dict(channel=j+1,nonzero_windows=0,zero_windows=0,flagged_windows=0,minimum_headroom_db=None,maximum_discrete_peak_dbfs=None) for j in range(ch)]
            for pos,k,raw in windows(source,ch,w,rate,frames,window_ms):
                peak=[0]*ch
                for i,v in enumerate(sample_values(raw,w)):j=i%ch;peak[j]=max(peak[j],abs(v))
                item=span(pos,k,rate);report=[]
                for j,x in enumerate(peak):
                    pk=x/fs;level=20*math.log10(pk) if x else None
                    headroom=target-level if level is not None else None
                    flag=headroom is not None and headroom<margin
                    s=summary[j]
                    if level is None:s["zero_windows"]+=1
                    else:
                        s["nonzero_windows"]+=1;h=round(headroom,6);l=round(level,6)
                        s["minimum_headroom_db"]=h if s["minimum_headroom_db"] is None else min(h,s["minimum_headroom_db"])
                        s["maximum_discrete_peak_dbfs"]=l if s["maximum_discrete_peak_dbfs"] is None else max(l,s["maximum_discrete_peak_dbfs"])
                    s["flagged_windows"]+=int(flag)
                    report.append(dict(channel=j+1,sample_peak_code=x,peak_fs=round(pk,10),peak_dbfs=None if level is None else round(level,6),
                                       headroom_to_target_db=None if headroom is None else round(headroom,6),
                                       unbounded_headroom_from_exact_zero_peak=level is None,
                                       exceeds_declared_target=level is not None and level>target,flag=flag))
                item["channels"]=report;item["flag"]=any(x["flag"] for x in report);rows.append(item)
    except (wave.Error,EOFError,OSError,ValueError,OverflowError) as e:raise ReviewError("invalid_or_unsupported_wave") from e
    flagged=sum(x["flag"] for x in rows);nonzero=sum(x["nonzero_windows"] for x in summary)
    result=dict(status="review" if flagged or not nonzero else "complete",analysis=info(ch,w,rate,frames,window_ms),
                thresholds=dict(declared_target_peak_dbfs=target,minimum_headroom_db=margin),
                total_windows=len(rows),flagged_windows=flagged,nonzero_channel_windows=nonzero,
                per_channel_summary=summary,windows=rows,
                reason="all_windows_exact_zero" if nonzero==0 else "declared_headroom_flag" if flagged else "no_declared_headroom_flag",
                limits="discrete PCM sample peak only; headroom relative to user-declared target, not true peak, clipping, perceived loudness or safe mastering")
    return (1 if flagged or not nonzero else 0),result
def review(root,relative,window_ms,target,margin):
    params(window_ms,target,margin)
    with open_wav(root,relative) as f:return analyze(f,window_ms,target,margin)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",required=True);p.add_argument("--wave",required=True);p.add_argument("--window-ms",required=True,type=int)
    p.add_argument("--target-peak-dbfs",required=True,type=float);p.add_argument("--min-headroom-db",required=True,type=float)
    a=p.parse_args()
    try:code,result=review(a.root,a.wave,a.window_ms,a.target_peak_dbfs,a.min_headroom_db)
    except ReviewError as e:code,result=2,dict(status="invalid_or_unavailable",reason=str(e))
    print(json.dumps(result,allow_nan=False,separators=(",",":")));return code
if __name__=="__main__":sys.exit(main())
