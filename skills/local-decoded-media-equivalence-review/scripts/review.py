"""Review canonical decoded sample identity after an authorized local MP4 remux."""
import argparse, hashlib, json, math, os, re, stat, subprocess, sys
from fractions import Fraction
from pathlib import Path

MAX_BYTES=1024**3
FORMATS={'yuv420p','yuv422p','yuv444p','yuv420p10le','yuv422p10le','yuv444p10le','rgb24','rgba','gray','gray16le'}
def locate(root,relative):
    p=Path.cwd()
    for raw,final_file in [(root,False),(relative,True)]:
        if not isinstance(raw,str) or len(raw)>240 or not re.fullmatch(r'[A-Za-z0-9_./-]+',raw):
            raise ValueError('path')
        parts=raw.split('/')
        for i,part in enumerate(parts):
            if not part or part.startswith('.') or '..' in part:raise ValueError('path')
            p=p/part;s=p.lstat()
            expected=stat.S_ISREG if final_file and i==len(parts)-1 else stat.S_ISDIR
            if stat.S_ISLNK(s.st_mode) or not expected(s.st_mode):raise ValueError('path type')
    s=p.stat()
    if p.suffix.lower()!='.mp4' or not 0<s.st_size<=MAX_BYTES:raise ValueError('file size or format')
    return p
def open_input(root,relative):
    # Anchor all opens to directory file descriptors. Never reopen the user pathname.
    locate(root,relative)
    if os.name!='posix' or not hasattr(os,'O_NOFOLLOW') or not hasattr(os,'O_DIRECTORY'):
        raise ValueError('secure local descriptor unavailable')
    directory=os.open('.',os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    fd=None
    try:
        parts=root.split('/')+relative.split('/')
        for part in parts[:-1]:
            new=os.open(part,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=directory)
            os.close(directory);directory=new
        fd=os.open(parts[-1],os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=directory)
        info=os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or not 0<info.st_size<=MAX_BYTES:
            raise ValueError('file size or kind')
        path=f'/proc/self/fd/{fd}' 
        if not os.path.exists(path):raise ValueError('secure local descriptor unavailable')
        return fd,path,(info.st_size,info.st_mtime_ns,info.st_ctime_ns)
    except BaseException:
        if fd is not None:os.close(fd)
        raise
    finally:os.close(directory)
def command(args, timeout, fd):
    os.lseek(fd,0,os.SEEK_SET)
    r=subprocess.run(args,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=timeout,check=True,pass_fds=(fd,))
    if len(r.stdout)>65536:raise ValueError('report size')
    return r.stdout.decode('utf-8')
def metadata(path,fd):
    args=['ffprobe','-v','error','-protocol_whitelist','file,pipe','-f','mov','-enable_drefs','0','-use_absolute_path','0','-show_entries',
          'format=duration:stream=codec_type,width,height,pix_fmt,avg_frame_rate,sample_rate,channels','-of','json','-i',str(path)]
    a=json.loads(command(args,20,fd));duration=float(a['format']['duration'])
    if not math.isfinite(duration) or not 0<duration<=600:raise ValueError('duration')
    v=next(x for x in a['streams'] if x.get('codec_type')=='video')
    s=next(x for x in a['streams'] if x.get('codec_type')=='audio')
    w,h=v['width'],v['height'];fmt=v['pix_fmt'];fps=Fraction(v['avg_frame_rate'])
    sr,channels=int(s['sample_rate']),s['channels']
    if not 1<=w<=1920 or not 1<=h<=1920 or fmt not in FORMATS or not 0<fps<=60:
        raise ValueError('unsupported video')
    if not 8000<=sr<=192000 or not 1<=channels<=8:raise ValueError('unsupported audio')
    return {'width':w,'height':h,'pixel_format':fmt,'sample_rate':sr,'channels':channels}
def digest(p,m,kind,fd):
    base=['ffmpeg','-nostdin','-v','error','-xerror','-protocol_whitelist','file,pipe','-f','mov','-enable_drefs','0','-use_absolute_path','0','-threads','1','-i',str(p)]
    if kind=='video':
        base+=['-map','0:v:0','-an','-sn','-dn','-vsync','0','-c:v','rawvideo','-threads','1','-pix_fmt',m['pixel_format']]
    elif kind=='audio':
        base+=['-map','0:a:0','-vn','-sn','-dn','-c:a','pcm_s32le']
    else:raise ValueError('stream')
    raw=command(base+['-f','hash','-hash','sha256','pipe:1'],150,fd).strip()
    match=re.fullmatch(r'SHA256=([0-9a-fA-F]{64})',raw)
    if not match or match.group(1).lower()==hashlib.sha256(b'').hexdigest():raise ValueError('empty or invalid digest')
    return match.group(1).lower()
def review(root,before,after):
    fd1,p,s1=open_input(root,before)
    try:
        fd2,q,s2=open_input(root,after)
        try:
            x,y=metadata(p,fd1),metadata(q,fd2)
            result={'sample_identity_verified':False,'scope':'decoded first video and audio streams only','timing_verified':False,'publication_authorized':False,'before_format':x,'after_format':y}
            if x!=y:return dict(result,status='review',reason='canonical_stream_formats_differ')
            video=[digest(path,x,'video',fd) for path,fd in [(p,fd1),(q,fd2)]]
            audio=[digest(path,x,'audio',fd) for path,fd in [(p,fd1),(q,fd2)]]
            for fd,expected in ((fd1,s1),(fd2,s2)):
                info=os.fstat(fd)
                if (info.st_size,info.st_mtime_ns,info.st_ctime_ns)!=expected:raise ValueError('input changed during decode')
            result.update(video_samples_equal=video[0]==video[1],audio_samples_equal=audio[0]==audio[1],video_sha256=video,audio_pcm32_sha256=audio)
            value=result['video_samples_equal'] and result['audio_samples_equal']
            return dict(result,status='samples_equal' if value else 'review',sample_identity_verified=value)
        finally:os.close(fd2)
    finally:os.close(fd1)
def main():
    parser=argparse.ArgumentParser();parser.add_argument('--root',required=True);parser.add_argument('--before',required=True);parser.add_argument('--after',required=True)
    args=parser.parse_args()
    try:r=review(args.root,args.before,args.after)
    except (OSError,ValueError,TypeError,KeyError,StopIteration,ZeroDivisionError,OverflowError,subprocess.SubprocessError):r={'status':'unavailable','sample_identity_verified':False,'publication_authorized':False}
    print(json.dumps(r,indent=2,allow_nan=False));return {'samples_equal':0,'review':1,'unavailable':2}[r['status']]
if __name__=='__main__':sys.exit(main())
