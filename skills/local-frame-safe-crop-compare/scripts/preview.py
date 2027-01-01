#!/usr/bin/env python3
"""Offline paired local frame ROI comparison preview of one local MP4."""
import argparse
import io
import json
import math
import os
from pathlib import Path
import shutil
import selectors
import stat
import subprocess
import sys
import time

MAX_FILE = 512 * 1024 * 1024
MAX_DURATION = 600.0
MAX_SIDE = 4096
MAX_PIXELS = 8_500_000
MAX_FRAME_PNG = 40 * 1024 * 1024
COMMAND_TIMEOUT = 15.0
TOTAL_TIMEOUT = 120.0


class ReviewError(Exception):
    def __init__(self, reason, unavailable=False, requested_seconds=None):
        super().__init__(reason)
        self.reason = reason
        self.unavailable = unavailable
        self.requested_seconds = requested_seconds


def open_root(root):
    if os.name != "posix" or not hasattr(os, "O_NOFOLLOW") or not hasattr(os, "O_DIRECTORY"):
        raise ReviewError("safe_local_descriptor_unavailable", True)
    p = Path(root)
    if ".." in p.parts:
        raise ReviewError("invalid_root")
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    try:
        fd = os.open("/" if p.is_absolute() else ".", flags)
    except (OSError, ValueError):
        raise ReviewError("invalid_or_symlink_root")
    try:
        for part in p.parts[1:] if p.is_absolute() else p.parts:
            if part in ("", "."):
                continue
            new = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = new
        return fd
    except (OSError, ValueError):
        os.close(fd)
        raise ReviewError("invalid_or_symlink_root")


def open_video(root, relative):
    relative = os.fspath(relative)
    p = Path(relative)
    if p.is_absolute() or not p.parts or any(part in ("", ".", "..") or part.startswith(".") for part in p.parts) or p.suffix.lower() != ".mp4" or "\\" in relative or ":" in relative:
        raise ReviewError("invalid_relative_mp4_path")
    directory = open_root(root)
    fd = None
    try:
        for part in p.parts[:-1]:
            new = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=directory)
            os.close(directory)
            directory = new
        fd = os.open(p.parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or not 1 <= info.st_size <= MAX_FILE:
            raise ReviewError("not_regular_or_size_out_of_bounds")
        for container in ("/proc/self/fd", "/dev/fd"):
            path = f"{container}/{fd}"
            if os.path.exists(path):
                return fd, path, info
        raise ReviewError("safe_local_descriptor_unavailable", True)
    except (OSError, ValueError):
        if fd is not None:
            os.close(fd)
        raise ReviewError("invalid_or_symlink_video_path")
    except ReviewError:
        if fd is not None:
            os.close(fd)
        raise
    finally:
        os.close(directory)


def bounded_local(args, fd, limit, timeout):
    """Read pipe incrementally; enforce real byte and deadline bounds before parsing."""
    proc = None
    sel = selectors.DefaultSelector()
    data = bytearray()
    deadline = time.monotonic() + timeout
    try:
        os.lseek(fd, 0, os.SEEK_SET)
        proc = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, pass_fds=(fd,))
        sel.register(proc.stdout, selectors.EVENT_READ, "stdout")
        sel.register(proc.stderr, selectors.EVENT_READ, "stderr")
        while sel.get_map():
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise ReviewError("local_decoder_timeout")
            events = sel.select(remaining)
            if not events:
                raise ReviewError("local_decoder_timeout")
            for key, _ in events:
                if key.data == "stderr":
                    error = os.read(key.fileobj.fileno(), 4096)
                    if error:
                        raise ReviewError("local_decoder_reported_error")
                    sel.unregister(key.fileobj)
                    continue
                chunk = os.read(key.fileobj.fileno(), min(65_536, limit - len(data) + 1))
                if not chunk:
                    sel.unregister(key.fileobj)
                    continue
                data.extend(chunk)
                if len(data) > limit:
                    raise ReviewError("local_decoder_output_limit_exceeded")
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise ReviewError("local_decoder_timeout")
        try:
            code = proc.wait(timeout=remaining)
        except subprocess.TimeoutExpired:
            raise ReviewError("local_decoder_timeout")
        if code != 0:
            raise ReviewError("local_decoder_failed_or_incomplete")
        return bytes(data)
    except OSError:
        raise ReviewError("local_decoder_unavailable", True)
    finally:
        sel.close()
        if proc is not None:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
            if proc.stdout is not None:
                proc.stdout.close()
            if proc.stderr is not None:
                proc.stderr.close()


def run_local(args, fd, deadline, limit):
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise ReviewError("total_decode_timeout")
    return bounded_local(args, fd, limit, min(COMMAND_TIMEOUT, remaining))


def probe(ffprobe, fd, path, deadline):
    args = [ffprobe, "-v", "error", "-protocol_whitelist", "file,pipe",
            "-f", "mov", "-enable_drefs", "0", "-use_absolute_path", "0",
            "-show_entries",
            "stream=index,codec_type,width,height,duration:stream_disposition=attached_pic:format=format_name",
            "-of", "json", "-i", path]
    raw = run_local(args, fd, deadline, 65536)
    try:
        data = json.loads(raw)
        if "mp4" not in data["format"]["format_name"].split(","):
            raise ValueError()
        streams = [s for s in data["streams"]
                   if s.get("codec_type") == "video" and not s.get("disposition", {}).get("attached_pic", 0)]
        if len(streams) != 1:
            raise ReviewError("ambiguous_or_missing_video_stream")
        s = streams[0]
        width, height, duration, index = int(s["width"]), int(s["height"]), float(s["duration"]), int(s["index"])
    except (KeyError, TypeError, ValueError, json.JSONDecodeError):
        raise ReviewError("mp4_probe_failed")
    if (not 1 <= width <= MAX_SIDE or not 1 <= height <= MAX_SIDE or
            width * height > MAX_PIXELS or not math.isfinite(duration) or not 0 < duration <= MAX_DURATION or index < 0):
        raise ReviewError("media_bounds_exceeded")
    return width, height, duration, index


def extract(ffmpeg, fd, path, index, requested, encoded_width, encoded_height, deadline, Image):
    # FFmpeg's default autorotation honors display orientation. We decode actual
    # frames, never use a still image or generated preview as a substitute.
    args = [ffmpeg, "-nostdin", "-v", "error", "-max_alloc", "67108864",
            "-protocol_whitelist", "file,pipe", "-ss", f"{requested:.6f}",
            "-f", "mov", "-enable_drefs", "0", "-use_absolute_path", "0",
            "-threads", "2", "-i", path, "-map", f"0:{index}",
            "-an", "-sn", "-dn", "-frames:v", "1", "-c:v", "png",
            "-threads", "1", "-f", "image2pipe", "pipe:1"]
    try:
        raw = run_local(args, fd, deadline, MAX_FRAME_PNG)
    except ReviewError as exc:
        raise ReviewError(exc.reason, exc.unavailable, requested)
    if not 0 < len(raw) <= MAX_FRAME_PNG:
        raise ReviewError("frame_extraction_failed", requested_seconds=requested)
    try:
        with Image.open(io.BytesIO(raw)) as image:
            if image.format != "PNG" or image.size not in {
                (encoded_width, encoded_height), (encoded_height, encoded_width)
            }:
                raise ReviewError("unsupported_frame_geometry_or_orientation", requested_seconds=requested)
            if max(image.size) > MAX_SIDE or image.width * image.height > MAX_PIXELS:
                raise ReviewError("decoded_frame_bounds_exceeded", requested_seconds=requested)
            image.load()
            return image.convert("RGB")
    except (OSError, ValueError, Image.DecompressionBombError):
        raise ReviewError("frame_image_unreadable", requested_seconds=requested)



MAX_PREVIEW_SIDE=1280
MAX_PREVIEW_PIXELS=1_500_000
MAX_OUTPUT_BYTES=24*1024*1024
HEADER=34


def path_parts(value,suffix):
    value=os.fspath(value)
    p=Path(value)
    if p.is_absolute() or not p.parts or any(part in ("",".","..") or part.startswith(".") for part in p.parts) or p.suffix.lower()!=suffix or "\\" in value or ":" in value:
        raise ReviewError("invalid_relative_output_png_path")
    return p.parts


def write_new_png(root, relative, data):
    """Create exactly one explicit new output; do not overwrite or follow links."""
    if not 0<len(data)<=MAX_OUTPUT_BYTES or not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ReviewError("invalid_or_oversize_preview_png")
    parts=path_parts(relative,".png")
    directory=open_root(root); fd=None; created=False
    try:
        for part in parts[:-1]:
            child=os.open(part,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=directory)
            os.close(directory);directory=child
        fd=os.open(parts[-1],os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=directory)
        created=True
        with os.fdopen(fd,"wb") as f:
            fd=None;f.write(data);f.flush();os.fsync(f.fileno())
    except OSError:
        if fd is not None:os.close(fd)
        if created:
            try:os.unlink(parts[-1],dir_fd=directory)
            except OSError:pass
        raise ReviewError("output_exists_or_cannot_create_new_png")
    finally:
        os.close(directory)



def validate(roi,w,h):
    if len(roi)!=4 or any(not math.isfinite(v) for v in roi) or not(0<=roi[0]<roi[2]<=1 and 0<=roi[1]<roi[3]<=1):
        raise ReviewError("invalid_normalized_roi")
    if type(w) is not int or type(h) is not int or not 128<=w<=1024 or not 64<=h<=1024 or w*h>1_000_000:
        raise ReviewError("invalid_requested_panel_dimensions")


def region(frame,roi,w,h,Image):
    x,y=frame.size
    box=(math.ceil(roi[0]*x),math.ceil(roi[1]*y),math.floor(roi[2]*x),math.floor(roi[3]*y))
    if box[2]-box[0]<2 or box[3]-box[1]<2:raise ReviewError("roi_too_small")
    with frame.crop(box) as cropped:
        # Preserve proportions, fit within exact requested canvas and pad neutral gray.
        factor=min(w/cropped.width,h/cropped.height)
        size=(min(w,max(1,round(cropped.width*factor))),min(h,max(1,round(cropped.height*factor))))
        with cropped.resize(size,Image.Resampling.LANCZOS) as resized:
            panel=Image.new("RGB",(w,h),(58,58,58))
            ox=(w-size[0])//2;oy=(h-size[1])//2;panel.paste(resized,(ox,oy))
    return panel,{"source_frame_dimensions":[x,y],"actual_crop_box_pixels":box,"crop_dimensions":[box[2]-box[0],box[3]-box[1]],
                  "resized_content_dimensions":size,"panel_content_offset":[ox,oy],"upscaled":factor>1}


def compose(a,b,roi_a,roi_b,w,h,Image,ImageDraw):
    validate(roi_a,w,h);validate(roi_b,w,h)
    left,la=region(a,roi_a,w,h,Image)
    try:
        right,rb=region(b,roi_b,w,h,Image)
        try:
            sheet=Image.new("RGB",(2*w,h+HEADER),(24,24,24))
            sheet.paste(left,(0,HEADER));sheet.paste(right,(w,HEADER))
            draw=ImageDraw.Draw(sheet);draw.text((4,4),"REFERENCE CROP",fill="white");draw.text((w+4,4),"CANDIDATE CROP",fill="white")
            data=io.BytesIO()
            try:sheet.save(data,format="PNG",compress_level=6);raw=data.getvalue()
            finally:sheet.close();data.close()
        finally:right.close()
    finally:left.close()
    if len(raw)>MAX_OUTPUT_BYTES:raise ReviewError("preview_output_too_large")
    return raw,{"reference":la,"candidate":rb,"panel_dimensions":[w,h],"preview_dimensions":[2*w,h+HEADER]}


def preview(root,reference,candidate,reference_time,candidate_time,roi_a,roi_b,w,h,output):
    fds=[];report={"status":"invalid"}
    try:
        path_parts(output,".png");validate(roi_a,w,h);validate(roi_b,w,h)
        if any(type(t) not in (int,float) or not math.isfinite(t) or not 0<=t<=MAX_DURATION for t in (reference_time,candidate_time)):raise ReviewError("invalid_requested_seconds")
        ffmpeg,ffprobe=shutil.which("ffmpeg"),shutil.which("ffprobe")
        if not ffmpeg or not ffprobe:raise ReviewError("ffmpeg_or_ffprobe_unavailable",True)
        try:from PIL import Image,ImageDraw
        except ImportError:raise ReviewError("pillow_unavailable",True)
        deadline=time.monotonic()+TOTAL_TIMEOUT;files=[]
        for video,t in ((reference,reference_time),(candidate,candidate_time)):
            fd,path,before=open_video(root,video);fds.append(fd)
            vw,vh,duration,index=probe(ffprobe,fd,path,deadline)
            if t>=duration-.05:raise ReviewError("sample_outside_video_duration")
            files.append((fd,path,before,vw,vh,index,t))
        def frame(e):
            fd,path,_,vw,vh,index,t=e
            return extract(ffmpeg,fd,path,index,t,vw,vh,deadline,Image)
        with frame(files[0]) as a,frame(files[1]) as b:
            data,details=compose(a,b,roi_a,roi_b,w,h,Image,ImageDraw)
        for fd,_,before,*_ in files:
            after=os.fstat(fd)
            if (before.st_size,before.st_mtime_ns,before.st_ctime_ns)!=(after.st_size,after.st_mtime_ns,after.st_ctime_ns):raise ReviewError("video_changed_during_preview")
        if time.monotonic()>deadline:raise ReviewError("total_decode_timeout")
        write_new_png(root,output,data)
        report.update(status="created",output_relative_png=output,output_bytes=len(data),requested_reference_seconds=reference_time,
                      requested_candidate_seconds=candidate_time,geometry=details)
        return 0,report
    except ReviewError as exc:report["status"]="unavailable" if exc.unavailable else "invalid";report["reason"]=exc.reason;return 2,report
    except (OSError,ValueError,OverflowError):report["reason"]="local_crop_preview_failed";return 2,report
    finally:
        for fd in fds:os.close(fd)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--root",required=True)
    p.add_argument("--reference",required=True);p.add_argument("--candidate",required=True)
    p.add_argument("--reference-time",type=float,required=True);p.add_argument("--candidate-time",type=float,required=True)
    p.add_argument("--reference-roi",nargs=4,type=float,required=True);p.add_argument("--candidate-roi",nargs=4,type=float,required=True)
    p.add_argument("--width",type=int,required=True);p.add_argument("--height",type=int,required=True);p.add_argument("--output",required=True)
    a=p.parse_args(argv);code,result=preview(a.root,a.reference,a.candidate,a.reference_time,a.candidate_time,a.reference_roi,a.candidate_roi,a.width,a.height,a.output)
    print(json.dumps(result,indent=2,sort_keys=True,allow_nan=False));return code
if __name__=="__main__":sys.exit(main())
