"""Paired first-video frame time and duration comparison on explicit local MP4s."""
import argparse, json, math, os, re, selectors, stat, subprocess, sys, time
from fractions import Fraction
from pathlib import Path
MAX_FILE=512*1024*1024
MAX_REPORT=8*1024*1024
MAX_FRAMES=36000
def open_media(root,rel):
    if os.name!='posix' or not hasattr(os,'O_NOFOLLOW') or not hasattr(os,'O_DIRECTORY'):raise ValueError('safe descriptors required')
    for v in (root,rel):
        if not isinstance(v,str) or len(v)>240 or not re.fullmatch(r'[A-Za-z0-9_./-]+',v) or any(not p or p.startswith('.') or '..' in p for p in v.split('/')):raise ValueError('relative path')
    if not rel.lower().endswith('.mp4'):raise ValueError('mp4 required')
    df=os.open('.',os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW);fd=None
    try:
        parts=root.split('/')+rel.split('/')
        for part in parts[:-1]:
            new=os.open(part,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=df)
            os.close(df);df=new
        fd=os.open(parts[-1],os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=df)
        st=os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or not 0<st.st_size<=MAX_FILE:raise ValueError('file bounds')
        path=f'/proc/self/fd/{fd}'
        if not os.path.exists(path):raise ValueError('safe descriptor unavailable')
        return fd,path
    except BaseException:
        if fd is not None:os.close(fd)
        raise
    finally:os.close(df)
def capture(args,fd,limit,timeout):
    os.lseek(fd,0,os.SEEK_SET)
    with subprocess.Popen(args,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,pass_fds=(fd,)) as proc:
        sel=selectors.DefaultSelector();data=bytearray();end=time.monotonic()+timeout
        try:
            sel.register(proc.stdout,selectors.EVENT_READ)
            while True:
                remaining=end-time.monotonic()
                if remaining<=0 or not sel.select(remaining):raise ValueError('probe timeout')
                chunk=os.read(proc.stdout.fileno(),65536)
                if not chunk:break
                data.extend(chunk)
                if len(data)>limit:raise ValueError('probe output bound')
            if proc.wait(timeout=max(.1,end-time.monotonic()))!=0:raise ValueError('probe failed')
            return json.loads(data.decode())
        finally:
            sel.close()
            if proc.poll() is None:proc.kill()
def integer(v):
    if type(v) is int:return v
    if type(v) is str and len(v)<=22 and re.fullmatch(r'-?\d+',v):return int(v)
    raise ValueError('integer tick missing')
def rational(v):
    if type(v) is not str or len(v)>32 or not re.fullmatch(r'\d+/\d+',v):raise ValueError('timebase')
    f=Fraction(v)
    if not 0<f<=60:raise ValueError('timebase')
    return f
def normalize(meta,frames):
    s=meta['streams'][0];base=rational(s['time_base']);fps=rational(s['avg_frame_rate'])
    start=integer(s['start_pts'])*base;span=integer(s['duration_ts'])*base
    if not 0<span<=600 or not -600<=start<=600:raise ValueError('stream duration')
    if not 1<=len(frames)<=MAX_FRAMES:raise ValueError('frame count bounds')
    timeline=[]
    for row in frames:
        pts=integer(row['best_effort_timestamp'])*base
        raw=row.get('duration',row.get('pkt_duration'))
        dur=integer(raw)*base
        if not -600<=pts<=1200 or not 0<=dur<=600:raise ValueError('time bounds')
        if timeline and pts<=timeline[-1][0]:raise ValueError('nonincreasing pts')
        timeline.append((pts,dur))
    return {'start':start,'span':span,'timeline':timeline,'fps':fps}
def read(root,rel):
    fd,p=open_media(root,rel)
    try:
        base=['ffprobe','-v','error','-protocol_whitelist','file,pipe','-f','mov','-enable_drefs','0','-use_absolute_path','0','-select_streams','v:0']
        meta=capture(base+['-show_entries','stream=time_base,avg_frame_rate,start_pts,duration_ts','-of','json','-i',p],fd,65536,15)
        v=meta['streams'][0]
        if not 0<integer(v['duration_ts'])*rational(v['time_base'])<=600 or not 0<rational(v['avg_frame_rate'])<=60:raise ValueError('bounds')
        frames=capture(base+['-show_frames','-show_entries','frame=best_effort_timestamp,duration,pkt_duration','-of','json','-i',p],fd,MAX_REPORT,45)
        return normalize(meta,frames['frames'])
    finally:os.close(fd)
def compare(a,b,tol):
    if tol<0 or tol>100:raise ValueError('tolerance')
    max_time=Fraction(str(tol))/1000
    x,y=a['timeline'],b['timeline'];paired=list(zip(x,y))
    pts=[abs(i[0]-j[0]) for i,j in paired];durs=[abs(i[1]-j[1]) for i,j in paired]
    sp=abs(a['span']-b['span']);st=abs(a['start']-b['start'])
    def ms(t):return float(t*1000)
    flags=[]
    if len(x)!=len(y):flags.append('frame_count_differs')
    if max(pts,default=0)>max_time:flags.append('frame_pts_differs')
    if max(durs,default=0)>max_time:flags.append('frame_duration_differs')
    if sp>max_time:flags.append('stream_duration_differs')
    if st>max_time:flags.append('stream_start_differs')
    return {'status':'review' if flags else 'time_equivalent','flags':flags,'frame_counts':[len(x),len(y)],'paired_count':len(paired),'max_pts_delta_ms':ms(max(pts,default=0)),'max_frame_duration_delta_ms':ms(max(durs,default=0)),'stream_duration_delta_ms':ms(sp),'stream_start_delta_ms':ms(st),'sample_identity_verified':False,'audio_verified':False,'publication_authorized':False}
def main():
    p=argparse.ArgumentParser();p.add_argument('--root',required=True);p.add_argument('--before',required=True);p.add_argument('--after',required=True);p.add_argument('--tolerance-ms',type=float,required=True);a=p.parse_args()
    try:
        if not math.isfinite(a.tolerance_ms) or not 0<=a.tolerance_ms<=100:raise ValueError('tolerance')
        r=compare(read(a.root,a.before),read(a.root,a.after),a.tolerance_ms)
    except (ValueError,IndexError,KeyError,TypeError,ZeroDivisionError,OSError,subprocess.SubprocessError,OverflowError):r={'status':'unavailable','publication_authorized':False}
    print(json.dumps(r,indent=2,allow_nan=False));return {'time_equivalent':0,'review':1,'unavailable':2}[r['status']]
if __name__=='__main__':sys.exit(main())
