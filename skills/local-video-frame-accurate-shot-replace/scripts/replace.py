"""Private exact-frame replacement with original source audio identity check."""
import argparse, json, os, re, stat, subprocess, sys
from fractions import Fraction
MAX_FILE=512*1024**2
def relative(v):
    return isinstance(v,str) and len(v)<=240 and re.fullmatch(r'[A-Za-z0-9_./-]+',v) and all(p and not p.startswith('.') and '..' not in p for p in v.split('/'))
def directory(root):
    if not relative(root) or os.name!='posix' or not hasattr(os,'O_NOFOLLOW'):raise ValueError('safe relative directory required')
    df=os.open('.',os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        for p in root.split('/'):
            new=os.open(p,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=df);os.close(df);df=new
        return df
    except BaseException:os.close(df);raise
def open_input(df,n):
    if not relative(n) or '/' in n or not n.lower().endswith('.mp4'):raise ValueError('explicit local input name')
    fd=os.open(n,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=df)
    if not stat.S_ISREG(os.fstat(fd).st_mode) or not 0<os.fstat(fd).st_size<=MAX_FILE:
        os.close(fd);raise ValueError('file bounds')
    return fd
def descriptor(fd):return f'/proc/self/fd/{fd}'
def run(args,fds,timeout=30,max_output=65536):
    for fd in fds:os.lseek(fd,0,os.SEEK_SET)
    p=subprocess.run(args,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,pass_fds=tuple(fds),timeout=timeout,check=True)
    if len(p.stdout)>max_output:raise ValueError('tool report bound')
    return p.stdout.decode('utf-8')
def local_input(fd):return ['-protocol_whitelist','file,pipe','-f','mov','-enable_drefs','0','-use_absolute_path','0','-i',descriptor(fd)]
def inspect(fd,audio):
    entries='stream=codec_type,codec_name,width,height,pix_fmt,sample_aspect_ratio,r_frame_rate,avg_frame_rate,nb_frames,duration,sample_rate,channels,time_base'
    d=json.loads(run(['ffprobe','-v','error','-show_entries',entries,'-of','json']+local_input(fd),[fd],30))
    v=[s for s in d['streams'] if s['codec_type']=='video'];a=[s for s in d['streams'] if s['codec_type']=='audio']
    if len(v)!=1 or len(a)!=int(audio) or len(d['streams'])!=len(v)+len(a):raise ValueError('stream layout')
    v=v[0];fps=Fraction(v['avg_frame_rate']);n=int(v['nb_frames']);w,h=v['width'],v['height']
    if v['codec_name']!='h264' or v['pix_fmt']!='yuv420p' or v.get('sample_aspect_ratio')!='1:1' or fps!=Fraction(v['r_frame_rate']) or not 1<=fps<=60 or not 2<=w<=1920 or not 2<=h<=1920 or w%2 or h%2 or not 1<=n<=36000 or not 0<float(v['duration'])<=600:raise ValueError('unsupported video')
    if abs(float(v['duration'])-float(Fraction(n,1)/fps))>.002:raise ValueError('cadence duration mismatch')
    # Match decoded presentation timestamps against declared constant frame cadence.
    frame_data=json.loads(run(['ffprobe','-v','error','-select_streams','v:0','-show_frames','-show_entries','frame=best_effort_timestamp','-of','json']+local_input(fd),[fd],60,8*1024*1024))
    pts=[int(z['best_effort_timestamp']) for z in frame_data['frames']]
    tick=Fraction(v['time_base'])
    if len(pts)!=n or tick<=0 or any((y-x)*tick!=1/fps for x,y in zip(pts,pts[1:])):raise ValueError('decoded cadence mismatch')
    rate=None;channels=None
    if audio:
        a=a[0];rate,channels=int(a['sample_rate']),a['channels']
        if a['codec_name']!='aac' or not 8000<=rate<=192000 or not 1<=channels<=8:raise ValueError('unsupported audio')
    return dict(width=w,height=h,fps=str(fps),frames=n,sample_rate=rate,channels=channels)
def decode_hash(fd):
    s=run(['ffmpeg','-nostdin','-v','error','-xerror']+local_input(fd)+['-map','0:a:0','-vn','-c:a','pcm_s32le','-f','hash','-hash','sha256','pipe:1'],[fd],90).strip()
    if not re.fullmatch(r'SHA256=[0-9a-f]{64}',s):raise ValueError('audio digest')
    return s
def replace(root,source,replacement,start,end,output):
    if len({source,replacement,output})!=3 or not all(relative(n) and '/' not in n and n.lower().endswith('.mp4') for n in (source,replacement,output)):raise ValueError('distinct explicit names required')
    df=directory(root);fds=[]
    try:
        for n in (source,replacement):fds.append(open_input(df,n))
        p,q=fds
        if not os.path.exists(descriptor(p)):raise ValueError('safe local descriptor unavailable')
        a,b=inspect(p,True),inspect(q,False)
        if not 0<start<end<a['frames'] or b['frames']!=end-start or any(a[k]!=b[k] for k in ['width','height','fps']):raise ValueError('shot interval or profile mismatch')
        digest=decode_hash(p)
        out=os.open(output,os.O_RDWR|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=df);fds.append(out)
        filters=f'[0:v]split=2[old1][old2];[old1]trim=end_frame={start},setpts=PTS-STARTPTS[v1];[1:v]setpts=PTS-STARTPTS[v2];[old2]trim=start_frame={end},setpts=PTS-STARTPTS[v3];[v1][v2][v3]concat=n=3:v=1:a=0,setsar=1[v]'
        run(['ffmpeg','-nostdin','-v','error','-xerror','-y','-threads','2']+local_input(p)+local_input(q)+['-filter_complex',filters,'-map','[v]','-map','0:a:0','-c:a','copy','-c:v','libx264','-threads','2','-preset','fast','-crf','19','-pix_fmt','yuv420p','-r',a['fps'],'-fps_mode','cfr','-movflags','+faststart','-f','mp4',descriptor(out)],fds,180)
        result=inspect(out,True)
        if result!=a:raise ValueError('output stream profile or frames changed')
        run(['ffmpeg','-nostdin','-v','error','-xerror']+local_input(out)+['-f','null','-'],[out],180)
        equal=(digest==decode_hash(out))
        return dict(status='technical_candidate' if equal else 'review',audio_samples_equal=equal,source_frames=a['frames'],replacement_frames=b['frames'],interval=[start,end],output_frames=result['frames'],full_decode=True,visual_quality_verified=False,publication_authorized=False)
    finally:
        for fd in fds:os.close(fd)
        os.close(df)
def main():
    p=argparse.ArgumentParser()
    for n in ('root','source','replacement','output'):p.add_argument('--'+n,required=True)
    for n in ('start','end'):p.add_argument('--'+n,type=int,required=True)
    a=p.parse_args()
    try:r=replace(a.root,a.source,a.replacement,a.start,a.end,a.output)
    except (OSError,ValueError,TypeError,KeyError,ZeroDivisionError,subprocess.SubprocessError,OverflowError):r={'status':'unavailable_or_review_required','publication_authorized':False}
    print(json.dumps(r,indent=2));return 0 if r.get('status')=='technical_candidate' else 1
if __name__=='__main__':sys.exit(main())
