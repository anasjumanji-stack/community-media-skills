"""Bounded read-only PCM WAV handling; only explicit safe local root-relative files."""
import array
import os
from pathlib import Path
import stat
import sys
import wave

MAX_FILE=128*1024*1024
MAX_DURATION=600
MAX_SAMPLES=32_000_000
MAX_WINDOWS=20000

class ReviewError(Exception):
    pass

def _root_fd(root):
    if os.name!="posix" or not all(hasattr(os,k) for k in ("O_DIRECTORY","O_NOFOLLOW","O_NONBLOCK")) or os.open not in os.supports_dir_fd:
        raise ReviewError("safe_no_follow_open_unavailable")
    p=Path(root)
    if ".." in p.parts:raise ReviewError("invalid_root")
    flags=os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW
    try:fd=os.open("/" if p.is_absolute() else ".",flags)
    except (OSError,ValueError) as e:raise ReviewError("invalid_or_symlink_root") from e
    try:
        for part in p.parts[1:] if p.is_absolute() else p.parts:
            if part in ("","."):continue
            new=os.open(part,flags,dir_fd=fd);os.close(fd);fd=new
        return fd
    except (OSError,ValueError) as e:
        os.close(fd);raise ReviewError("invalid_or_symlink_root") from e

def open_wav(root,relative):
    s=os.fspath(relative);p=Path(s)
    if p.is_absolute() or not p.parts or p.suffix.lower()!=".wav" or "\\" in s or ":" in s or any(x in ("",".","..") or x.startswith(".") for x in p.parts):
        raise ReviewError("invalid_relative_wave_path")
    directory=_root_fd(root);fd=None
    try:
        for part in p.parts[:-1]:
            new=os.open(part,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=directory);os.close(directory);directory=new
        fd=os.open(p.parts[-1],os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=directory)
        info=os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or not 1<=info.st_size<=MAX_FILE:
            raise ReviewError("not_regular_or_size_out_of_bounds")
        return os.fdopen(fd,"rb")
    except (OSError,ValueError) as e:
        if fd is not None:os.close(fd)
        raise ReviewError("invalid_or_symlink_wave_path") from e
    except ReviewError:
        if fd is not None:os.close(fd)
        raise
    finally:os.close(directory)

def sample_values(raw,width):
    if width==1:return (b-128 for b in raw)
    if width in (2,4):
        a=array.array("h" if width==2 else "i")
        if a.itemsize==width:
            a.frombytes(raw)
            if sys.byteorder!="little":a.byteswap()
            return iter(a)
    return (int.from_bytes(raw[i:i+width],"little",signed=True) for i in range(0,len(raw),width))

def read_meta(source,minimum_channels=1):
    channels,width,rate,frames=(source.getnchannels(),source.getsampwidth(),source.getframerate(),source.getnframes())
    if source.getcomptype()!="NONE" or not minimum_channels<=channels<=8 or width not in (1,2,3,4) or not 8000<=rate<=96000:
        raise ReviewError("unsupported_pcm_format")
    if frames<=0 or frames>rate*MAX_DURATION or frames*channels>MAX_SAMPLES:
        raise ReviewError("audio_duration_or_sample_bounds_exceeded")
    return channels,width,rate,frames

def windows(source,channels,width,rate,frames,window_ms):
    n=(rate*window_ms+500)//1000
    if n<1 or (frames+n-1)//n>MAX_WINDOWS:raise ReviewError("window_count_bounds_exceeded")
    pos=0
    while pos<frames:
        k=min(n,frames-pos);raw=source.readframes(k)
        if len(raw)!=k*width*channels:raise ReviewError("truncated_pcm_data")
        yield pos,k,raw
        pos+=k

def info(channels,width,rate,frames,window_ms):
    return dict(channels=channels,bits_per_sample=width*8,sample_rate_hz=rate,frames=frames,
                duration_seconds=round(frames/rate,6),window_ms_requested=window_ms,
                window_frames=(rate*window_ms+500)//1000)

def span(pos,k,rate):
    return dict(start_frame=pos,end_frame_exclusive=pos+k,start_seconds=round(pos/rate,6),
                end_seconds=round((pos+k)/rate,6),frames=k)
