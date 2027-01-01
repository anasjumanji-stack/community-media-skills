#!/usr/bin/env python3
"""Read-only adjacent-window PCM RMS-envelope discontinuity diagnostic."""
import argparse,json,math,sys,wave
from pcm_io import ReviewError,open_wav,read_meta,windows,info,span,sample_values

def bound(v,lo,hi,reason):
    if type(v) not in (int,float) or not math.isfinite(v) or not lo<=v<=hi:raise ReviewError(reason)
    return float(v)
def params(window_ms,max_jump,floor):
    if type(window_ms) is not int or not 250<=window_ms<=10000:raise ReviewError("invalid_window_ms")
    return bound(max_jump,.1,60,"invalid_max_rms_jump_db"),bound(floor,-100,-10,"invalid_rms_floor_dbfs")
def analyze(handle,window_ms,max_jump,floor):
    max_jump,floor=params(window_ms,max_jump,floor)
    try:
        with wave.open(handle,"rb") as source:
            ch,w,rate,frames=read_meta(source);fs=1<<(w*8-1)
            prior=None;rows=[];transitions=[];summary=[dict(channel=j+1,assessable_pairs=0,unassessable_pairs=0,flagged_pairs=0) for j in range(ch)]
            for pos,k,raw in windows(source,ch,w,rate,frames,window_ms):
                sq=[0]*ch
                for i,v in enumerate(sample_values(raw,w)):sq[i%ch]+=v*v
                rms=[math.sqrt(x/k)/fs for x in sq]
                levels=[20*math.log10(x) if x>0 else None for x in rms]
                assess=[x is not None and x>=floor for x in levels]
                window=span(pos,k,rate)
                window["channels"]=[dict(channel=j+1,rms_fs=round(rms[j],10),rms_dbfs=None if levels[j] is None else round(levels[j],6),assessable=assess[j]) for j in range(ch)]
                rows.append(window)
                if prior is not None:
                    old_pos,old_k,old_levels,old_assess=prior
                    t=dict(previous_start_frame=old_pos,previous_end_frame_exclusive=pos,
                           boundary_frame=pos,boundary_seconds=round(pos/rate,6),
                           next_end_frame_exclusive=pos+k,previous_frames=old_k,next_frames=k,channels=[])
                    for j in range(ch):
                        valid=old_assess[j] and assess[j]
                        delta=levels[j]-old_levels[j] if valid else None
                        flag=valid and abs(delta)>max_jump
                        report=dict(channel=j+1,assessable=valid,signed_rms_jump_db=None if delta is None else round(delta,6),
                                    absolute_rms_jump_db=None if delta is None else round(abs(delta),6),
                                    flag=flag,reason="previous_or_next_below_floor_or_zero" if not valid else "above_declared_jump_threshold" if flag else "assessable")
                        t["channels"].append(report);s=summary[j]
                        s["assessable_pairs" if valid else "unassessable_pairs"]+=1;s["flagged_pairs"]+=int(flag)
                    t["flag"]=any(x["flag"] for x in t["channels"]);transitions.append(t)
                prior=(pos,k,levels,assess)
    except (wave.Error,EOFError,OSError,ValueError,OverflowError) as e:raise ReviewError("invalid_or_unsupported_wave") from e
    n=sum(x["assessable_pairs"] for x in summary);flagged=sum(t["flag"] for t in transitions)
    result=dict(status="review" if flagged or not n else "complete",analysis=info(ch,w,rate,frames,window_ms),
                thresholds=dict(max_absolute_adjacent_rms_jump_db=max_jump,rms_activity_floor_dbfs=floor),
                windows_count=len(rows),adjacent_pairs_count=len(transitions),flagged_boundary_count=flagged,
                assessable_channel_pairs=n,unassessable_channel_pairs=len(transitions)*ch-n,
                per_channel_summary=summary,windows=rows,adjacent_transitions=transitions,
                reason="no_assessable_adjacent_pairs" if not n else "declared_rms_jump_flag" if flagged else "no_declared_adjacent_rms_jump_flag",
                limits="coarse adjacent RMS windows, not exact cut detection, phase, reference drift, clipping, dynamics, or audibility diagnosis")
    return (1 if flagged or not n else 0),result
def review(root,relative,window_ms,max_jump,floor):
    params(window_ms,max_jump,floor)
    with open_wav(root,relative) as f:return analyze(f,window_ms,max_jump,floor)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",required=True);p.add_argument("--wave",required=True);p.add_argument("--window-ms",required=True,type=int)
    p.add_argument("--max-rms-jump-db",required=True,type=float);p.add_argument("--rms-activity-floor-dbfs",required=True,type=float)
    a=p.parse_args()
    try:code,result=review(a.root,a.wave,a.window_ms,a.max_rms_jump_db,a.rms_activity_floor_dbfs)
    except ReviewError as e:code,result=2,dict(status="invalid_or_unavailable",reason=str(e))
    print(json.dumps(result,allow_nan=False,separators=(",",":")));return code
if __name__=="__main__":sys.exit(main())
