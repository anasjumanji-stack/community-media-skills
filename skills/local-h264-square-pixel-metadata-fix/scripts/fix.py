"""Private metadata-only H264 square-pixel repair with decoded sample checks."""
import argparse,json,math,os,re,stat,subprocess,sys
from fractions import Fraction
MAX_FILE=512*1024*1024
def safe(v):return isinstance(v,str) and len(v)<=240 and re.fullmatch(r'[A-Za-z0-9_./-]+',v) and all(p and not p.startswith('.') and '..' not in p for p in v.split('/'))
def rootfd(root):
    if not safe(root) or os.name!='posix' or not hasattr(os,'O_NOFOLLOW'):raise ValueError('local safe root')
    df=os.open('.',os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        for p in root.split('/'):
            new=os.open(p,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=df);os.close(df);df=new
        return df
    except BaseException:os.close(df);raise
def path(fd):return f'/proc/self/fd/{fd}'
def input_args(fd):return ['-protocol_whitelist','file,pipe','-f','mov','-enable_drefs','0','-use_absolute_path','0','-i',path(fd)]
def run(args,fds,time=30):
    for fd in fds:os.lseek(fd,0,os.SEEK_SET)
    r=subprocess.run(args,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,pass_fds=tuple(fds),timeout=time,check=True)
    if len(r.stdout)>65536:raise ValueError('report bound')
    return r.stdout.decode()
def metadata(fd):
    a=json.loads(run(['ffprobe','-v','error','-show_entries','format=duration:stream=codec_type,codec_name,width,height,pix_fmt,sample_aspect_ratio,display_aspect_ratio,r_frame_rate,duration,sample_rate,channels','-of','json']+input_args(fd),[fd]))
    all_s=a['streams'];v=[x for x in all_s if x['codec_type']=='video'];au=[x for x in all_s if x['codec_type']=='audio']
    if len(v)!=1 or len(au)>1 or len(all_s)!=len(v)+len(au):raise ValueError('stream layout')
    v=v[0];w,h=v['width'],v['height'];fps=Fraction(v['r_frame_rate']);d=float(a['format']['duration'])
    if not math.isfinite(d) or not 0<d<=600 or not 1<=fps<=60 or not 2<=w<=1920 or not 2<=h<=1920 or w%2 or h%2 or v['codec_name']!='h264' or v['pix_fmt']!='yuv420p':raise ValueError('unsupported profile')
    info={'width':w,'height':h,'fps':str(fps),'duration':d,'sar':v.get('sample_aspect_ratio'),'dar':v.get('display_aspect_ratio'),'video_duration':float(v['duration']),'audio':None}
    if au:
        a=au[0]
        if a['codec_name']!='aac' or not 1<=a['channels']<=8 or not 8000<=int(a['sample_rate'])<=192000:raise ValueError('unsupported audio')
        info['audio']={'channels':a['channels'],'sample_rate':int(a['sample_rate']),'duration':float(a['duration'])}
    return info
def digest(fd,kind):
    base=['ffmpeg','-nostdin','-v','error','-xerror','-threads','1']+input_args(fd)
    if kind=='video':args=['-map','0:v:0','-an','-sn','-dn','-vsync','0','-c:v','rawvideo','-threads','1','-pix_fmt','yuv420p']
    elif kind=='audio':args=['-map','0:a:0','-vn','-sn','-dn','-c:a','pcm_s32le']
    else:raise ValueError('stream')
    r=run(base+args+['-f','hash','-hash','sha256','pipe:1'],[fd],150).strip()
    if not re.fullmatch(r'SHA256=[0-9a-f]{64}',r):raise ValueError('digest')
    return r
def repair(root,source,output,width,height):
    if source==output or not all(safe(n) and '/' not in n and n.lower().endswith('.mp4') for n in (source,output)):raise ValueError('distinct explicit MP4 names')
    df=rootfd(root);fds=[]
    try:
        f=os.open(source,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=df);fds.append(f)
        st=os.fstat(f)
        if not stat.S_ISREG(st.st_mode) or not 0<st.st_size<=MAX_FILE or not os.path.exists(path(f)):raise ValueError('input bounds')
        before=metadata(f)
        if (before['width'],before['height'])!=(width,height):raise ValueError('raster mismatch')
        old=[digest(f,'video')]+([digest(f,'audio')] if before['audio'] else [])
        out=os.open(output,os.O_RDWR|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=df);fds.append(out)
        run(['ffmpeg','-nostdin','-v','error','-xerror','-y']+input_args(f)+['-map','0:v:0','-map','0:a:0?','-c','copy','-bsf:v','h264_metadata=sample_aspect_ratio=1/1','-aspect',f'{width}:{height}','-movflags','+faststart','-f','mp4',path(out)],fds,60)
        after=metadata(out);new=[digest(out,'video')]+([digest(out,'audio')] if after['audio'] else [])
        run(['ffmpeg','-nostdin','-v','error','-xerror']+input_args(out)+['-f','null','-'],[out],150)
        clocks=all(math.isfinite(i) for i in [before['duration'],after['duration'],before['video_duration'],after['video_duration']]) and all(abs(before[k]-after[k])<=.002 for k in ['duration','video_duration'])
        same_audio_shape=(before['audio'] is None and after['audio'] is None) or (before['audio'] and after['audio'] and before['audio']['channels']==after['audio']['channels'] and before['audio']['sample_rate']==after['audio']['sample_rate'] and math.isfinite(before['audio']['duration']) and abs(before['audio']['duration']-after['audio']['duration'])<=.002)
        valid=bool(old==new and clocks and same_audio_shape and all(before[k]==after[k] for k in ['width','height','fps']) and after['sar']=='1:1' and Fraction(after['dar'].replace(':','/'))==Fraction(width,height))
        return {'status':'technical_candidate' if valid else 'review','decoded_samples_equal':old==new,'duration_metadata_within_tolerance':clocks,'after':after,'full_decode':True,'timing_verified':False,'visual_quality_verified':False,'publication_authorized':False}
    finally:
        for fd in fds:os.close(fd)
        os.close(df)
def main():
    p=argparse.ArgumentParser()
    for n in ['root','source','output']:p.add_argument('--'+n,required=True)
    for n in ['width','height']:p.add_argument('--'+n,type=int,required=True)
    a=p.parse_args()
    try:r=repair(a.root,a.source,a.output,a.width,a.height)
    except (OSError,ValueError,TypeError,KeyError,IndexError,ZeroDivisionError,subprocess.SubprocessError,OverflowError):r={'status':'unavailable_or_review_required','publication_authorized':False}
    print(json.dumps(r,indent=2,allow_nan=False));return 0 if r['status']=='technical_candidate' else 1
if __name__=='__main__':sys.exit(main())
