#!/usr/bin/env python3
"""Offline side-by-side actual paired-frame difference heatmap diagnostic of one local MP4."""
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


def compose(a,b,Image,ImageDraw,ImageChops):
    if a.mode!="RGB" or b.mode!="RGB" or a.size!=b.size:
        raise ReviewError("preview_requires_equal_decoded_rgb_geometry")
    w,h=a.size
    if w<128 or h<64 or max(w,h)>MAX_PREVIEW_SIDE or w*h>MAX_PREVIEW_PIXELS:
        raise ReviewError("preview_frame_dimensions_out_of_bounds")
    # max per-channel absolute RGB difference as scalar 0..255.
    with ImageChops.difference(a,b) as diff:
        r,g,blue=diff.split()
        try:
            with ImageChops.lighter(r,g) as rg:
                with ImageChops.lighter(rg,blue) as scalar:
                    # black (0), red (85), yellow (170), white (255).
                    lut=[]
                    for v in range(256):
                        lut.extend((min(255,v*3),min(255,max(0,(v-85)*3)),min(255,max(0,(v-170)*3))))
                    scalar.putpalette(lut)
                    heat=scalar.convert("RGB")
        finally:
            r.close();g.close();blue.close()
    try:
        sheet=Image.new("RGB",(w*3,h+HEADER),(24,24,24))
        sheet.paste(a,(0,HEADER));sheet.paste(b,(w,HEADER));sheet.paste(heat,(2*w,HEADER))
        draw=ImageDraw.Draw(sheet)
        for x,label in ((0,"REFERENCE"),(w,"CANDIDATE"),(2*w,"MAX |RGB DIFF|")):
            draw.text((x+4,4),label,fill="white")
        # Keep legend text within third panel; the legend only occupies header.
        if w>=240:draw.text((2*w+4,18),"0 black  /  85 red  /  170 yellow  /  255 white",fill="white")
        out=io.BytesIO()
        try:
            sheet.save(out,format="PNG",compress_level=6)
            data=out.getvalue()
        finally:sheet.close();out.close()
    finally:heat.close()
    if len(data)>MAX_OUTPUT_BYTES:raise ReviewError("preview_output_too_large")
    return data


def preview(root,reference,candidate,reference_time,candidate_time,output):
    fds=[];report={"status":"invalid"}
    try:
        path_parts(output,".png")
        if any(type(t) not in (int,float) or not math.isfinite(t) or not 0<=t<=MAX_DURATION for t in (reference_time,candidate_time)):
            raise ReviewError("invalid_requested_seconds")
        ffmpeg,ffprobe=shutil.which("ffmpeg"),shutil.which("ffprobe")
        if not ffmpeg or not ffprobe:raise ReviewError("ffmpeg_or_ffprobe_unavailable",True)
        try:from PIL import Image,ImageDraw,ImageChops
        except ImportError:raise ReviewError("pillow_unavailable",True)
        deadline=time.monotonic()+TOTAL_TIMEOUT
        files=[]
        for video,t in ((reference,reference_time),(candidate,candidate_time)):
            fd,path,before=open_video(root,video);fds.append(fd)
            w,h,duration,index=probe(ffprobe,fd,path,deadline)
            if t>=duration-.05:raise ReviewError("sample_outside_video_duration")
            if max(w,h)>MAX_PREVIEW_SIDE or w*h>MAX_PREVIEW_PIXELS or min(w,h)<64:raise ReviewError("preview_frame_dimensions_out_of_bounds")
            files.append((fd,path,before,w,h,index,t))
        def frame(item):
            fd,path,_,w,h,index,t=item
            return extract(ffmpeg,fd,path,index,t,w,h,deadline,Image)
        with frame(files[0]) as a,frame(files[1]) as b:
            data=compose(a,b,Image,ImageDraw,ImageChops)
            size=a.size
        for fd,_,before,*_ in files:
            after=os.fstat(fd)
            if (before.st_size,before.st_mtime_ns,before.st_ctime_ns)!=(after.st_size,after.st_mtime_ns,after.st_ctime_ns):raise ReviewError("video_changed_during_preview")
        if time.monotonic()>deadline:raise ReviewError("total_decode_timeout")
        write_new_png(root,output,data)
        report.update(status="created",output_relative_png=output,source_frame_width=size[0],source_frame_height=size[1],
                      requested_reference_seconds=reference_time,requested_candidate_seconds=candidate_time,
                      preview_image_width=size[0]*3,preview_image_height=size[1]+HEADER,
                      difference_scalar="maximum absolute RGB channel difference, 0-255",output_bytes=len(data))
        return 0,report
    except ReviewError as exc:
        report["status"]="unavailable" if exc.unavailable else "invalid";report["reason"]=exc.reason;return 2,report
    except (OSError,ValueError,OverflowError):
        report["reason"]="local_preview_failed";return 2,report
    finally:
        for fd in fds:os.close(fd)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",required=True);p.add_argument("--reference",required=True);p.add_argument("--candidate",required=True)
    p.add_argument("--reference-time",type=float,required=True);p.add_argument("--candidate-time",type=float,required=True)
    p.add_argument("--output",required=True)
    a=p.parse_args(argv);code,result=preview(a.root,a.reference,a.candidate,a.reference_time,a.candidate_time,a.output)
    print(json.dumps(result,indent=2,sort_keys=True,allow_nan=False));return code
if __name__=="__main__":sys.exit(main())
