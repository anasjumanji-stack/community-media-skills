#!/usr/bin/env python3
"""Read-only selected PCM representative-frequency Goertzel proxy comparison."""
import argparse,json,math,re,sys,wave
from pcm_io import ReviewError,open_wav,read_meta,span,sample_values
MAX_RECURRENCES=4_000_000
MAX_PROBES=24
def number(v,lo,hi,reason):
    if type(v) not in (int,float) or not math.isfinite(v) or not lo<=v<=hi:raise ReviewError(reason)
    return float(v)
def integer(v,lo,hi,reason):
    if type(v) is not int or not lo<=v<=hi:raise ReviewError(reason)
    return v
def parse_group(s):
    try:
        name,fs=s.split(":",1)
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,23}",name):raise ValueError
        pieces=fs.split(",")
        if not 1<=len(pieces)<=8 or any(not x or len(x)>24 for x in pieces):raise ValueError
        return name,tuple(float(x) for x in pieces)
    except (ValueError,AttributeError) as e:raise argparse.ArgumentTypeError("expected NAME:FREQUENCY_HZ[,FREQUENCY_HZ...]") from e
def validate_groups(groups):
    if not isinstance(groups,(tuple,list)) or not 2<=len(groups)<=6:raise ReviewError("requires_two_to_six_frequency_groups")
    names=set();all_freq=set();clean=[]
    for g in groups:
        if not isinstance(g,(tuple,list)) or len(g)!=2:raise ReviewError("invalid_group")
        name,seq=g
        if type(name) is not str or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,23}",name) or name in names:
            raise ReviewError("invalid_or_duplicate_group_name")
        if not isinstance(seq,(tuple,list)) or not 1<=len(seq)<=8:raise ReviewError("invalid_group_probe_count")
        names.add(name);f=[]
        for v in seq:
            hz=number(v,20,40000,"invalid_frequency")
            if hz in all_freq:raise ReviewError("duplicate_frequency_probe")
            all_freq.add(hz);f.append(hz)
        clean.append((name,tuple(f)))
    if len(all_freq)>MAX_PROBES:raise ReviewError("frequency_probe_budget_exceeded")
    return tuple(clean)
def params(start,total,win,groups,floor):
    integer(start,0,32_000_000,"invalid_start_frame");integer(total,256,65536,"invalid_analysis_frames")
    integer(win,256,8192,"invalid_window_frames")
    if win>total or (total+win-1)//win>32:raise ReviewError("invalid_window_count")
    clean=validate_groups(groups);floor=number(floor,-100,-10,"invalid_ac_rms_activity_floor_dbfs")
    return clean,floor
def goertzel_power(samples,hz,rate,window_sum):
    coefficient=2*math.cos(2*math.pi*hz/rate);s1=s2=0.
    for v in samples:
        s=v+coefficient*s1-s2;s2=s1;s1=s
    energy=max(0.,s1*s1+s2*s2-coefficient*s1*s2)
    # normalized squared coherent-amplitude proxy (not integrated band or calibrated PSD).
    return 4*energy/(window_sum*window_sum)
def evaluate_channel(values,fs,rate,groups,floor):
    k=len(values);mean=sum(values)/k;center=[(x-mean)/fs for x in values]
    rms=math.sqrt(sum(x*x for x in center)/k);db=20*math.log10(rms) if rms>0 else None
    result=dict(ac_rms_fs=round(rms,10),ac_rms_dbfs=None if db is None else round(db,6),assessable=False,groups=[],highest_mean_proxy_group=None)
    if k<256 or any(hz*k/rate<2 for _,freqs in groups for hz in freqs):
        result["reason"]="partial_window_too_short_for_declared_probes";return result
    if rms==0 or db<floor:
        result["reason"]="zero_or_below_ac_activity_floor";return result
    hann=[.5-.5*math.cos(2*math.pi*i/(k-1)) for i in range(k)];ws=sum(hann)
    tapered=[x*w for x,w in zip(center,hann)]
    reports=[]
    for name,freqs in groups:
        powers=[goertzel_power(tapered,hz,rate,ws) for hz in freqs]
        mean_power=sum(powers)/len(powers);reports.append((name,freqs,powers,mean_power))
    total=sum(x[3] for x in reports);maximum=max(x[3] for x in reports)
    if maximum<=0:
        result["reason"]="no_positive_probe_proxy";return result
    best=next(x[0] for x in reports if x[3]==maximum)
    result.update(assessable=True,reason="representative_probes_computed",highest_mean_proxy_group=best,
                  groups=[dict(name=name,frequency_probes=[dict(hz=hz,power_proxy=p) for hz,p in zip(frequencies,powers)],
                               mean_probe_power_proxy=mean_power,share_of_group_mean_proxies=mean_power/total,
                               relative_to_highest_mean_db=10*math.log10(mean_power/maximum) if mean_power>0 else None)
                          for name,frequencies,powers,mean_power in reports])
    return result
def analyze(handle,start,total,win,groups,floor):
    groups,floor=params(start,total,win,groups,floor)
    try:
        with wave.open(handle,"rb") as source:
            ch,w,rate,frames=read_meta(source)
            if start+total>frames:raise ReviewError("selected_segment_outside_wave")
            freq_count=sum(len(g[1]) for g in groups)
            if total*ch*freq_count>MAX_RECURRENCES:raise ReviewError("goertzel_recurrence_budget_exceeded")
            for _,freqs in groups:
                for hz in freqs:
                    if hz>=rate*.5 or hz*win/rate<2:raise ReviewError("frequency_outside_nyquist_or_window_cycle_bound")
            source.setpos(start);rows=[];pos=0;fs=1<<(w*8-1)
            while pos<total:
                k=min(win,total-pos);raw=source.readframes(k)
                if len(raw)!=k*ch*w:raise ReviewError("truncated_pcm_data")
                values=list(sample_values(raw,w));item=span(start+pos,k,rate)
                item["channels"]=[dict(channel=j+1,**evaluate_channel(values[j::ch],fs,rate,groups,floor)) for j in range(ch)]
                rows.append(item);pos+=k
    except (wave.Error,EOFError,OSError,ValueError,OverflowError) as e:raise ReviewError("invalid_or_unsupported_wave") from e
    count=sum(x["assessable"] for w in rows for x in w["channels"])
    result=dict(status="complete" if count else "review",
                analysis=dict(channels=ch,bits_per_sample=w*8,sample_rate_hz=rate,total_frames=frames,segment_start_frame=start,
                              segment_end_frame_exclusive=start+total,analysis_frames=total,window_frames=win,windows=len(rows),
                              frequency_probe_count=freq_count,recurrence_operations_upper_bound=total*ch*freq_count),
                declared_groups=[dict(name=name,frequencies_hz=list(freqs)) for name,freqs in groups],ac_activity_floor_dbfs=floor,
                assessable_channel_windows=count,unassessable_channel_windows=len(rows)*ch-count,windows=rows,
                limits="mean-centered Hann-windowed representative-frequency Goertzel squared coherent-amplitude proxies; group means, not integrated band energy/PSD, pitch, speech/music recognition, commercial suitability or quality")
    return (0 if count else 1),result
def review(root,relative,start,total,win,groups,floor):
    params(start,total,win,groups,floor)
    with open_wav(root,relative) as f:return analyze(f,start,total,win,groups,floor)
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--root",required=True);p.add_argument("--wave",required=True)
    p.add_argument("--start-frame",required=True,type=int);p.add_argument("--analysis-frames",required=True,type=int);p.add_argument("--window-frames",required=True,type=int)
    p.add_argument("--group",required=True,action="append",type=parse_group);p.add_argument("--ac-activity-floor-dbfs",required=True,type=float)
    a=p.parse_args()
    try:code,result=review(a.root,a.wave,a.start_frame,a.analysis_frames,a.window_frames,a.group,a.ac_activity_floor_dbfs)
    except ReviewError as e:code,result=2,dict(status="invalid_or_unavailable",reason=str(e))
    print(json.dumps(result,allow_nan=False,separators=(",",":")));return code
if __name__=="__main__":sys.exit(main())
