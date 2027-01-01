#!/usr/bin/env python3
"""Offline consecutive near-black frame sample screen of one local MP4."""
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


def sample_times(start,end,step,luma,min_coverage):
    if any(not math.isfinite(x) for x in (start,end,step)) or not 0<=start<=end<=MAX_DURATION or not .1<=step<=60:
        raise ReviewError("invalid_sampling_grid")
    if type(luma) is not int or not 0<=luma<=64 or not math.isfinite(min_coverage) or not .8<=min_coverage<=1:
        raise ReviewError("invalid_darkness_thresholds")
    count=math.floor((end-start)/step+1e-9)+1
    if not 2<=count<=40:raise ReviewError("sample_count_out_of_bounds")
    return [round(start+i*step,6) for i in range(count)]


def measure(frame,luma,min_coverage):
    with frame.convert("L") as gray:hist=gray.histogram()
    n=sum(hist);dark=sum(hist[:luma+1])
    fraction=dark/n
    return {"pixels":n,"near_black_pixels":dark,"near_black_fraction":fraction,"candidate":fraction>=min_coverage}


def runs(entries):
    out=[];current=[]
    for e in entries+[{}]:
        if e.get("candidate") is True and e.get("status")=="measured":
            current.append(e["requested_seconds"])
        elif current:
            out.append({"first_sample_seconds":current[0],"last_sample_seconds":current[-1],
                        "consecutive_candidate_samples":len(current),"sample_span_seconds":round(current[-1]-current[0],6)})
            current=[]
    return out


def review(root,video,start,end,step,luma,min_coverage):
    fd=None;report={"status":"invalid","frames":[]}
    try:
        times=sample_times(start,end,step,luma,min_coverage)
        ffmpeg,ffprobe=shutil.which("ffmpeg"),shutil.which("ffprobe")
        if not ffmpeg or not ffprobe:raise ReviewError("ffmpeg_or_ffprobe_unavailable",True)
        try:from PIL import Image
        except ImportError:raise ReviewError("pillow_unavailable",True)
        deadline=time.monotonic()+TOTAL_TIMEOUT
        fd,path,before=open_video(root,video)
        vw,vh,duration,index=probe(ffprobe,fd,path,deadline)
        report["media"]={"encoded_width":vw,"encoded_height":vh,"duration_seconds":duration}
        report["thresholds"]={"start_seconds":start,"end_at_or_before_seconds":end,"step_seconds":step,
                              "max_luminance_8bit":luma,"minimum_near_black_fraction":min_coverage}
        if end>=duration-.05 or any(t>=duration-.05 for t in times):raise ReviewError("sample_outside_video_duration")
        geometry=None;failed=False;unavailable=False
        for t in times:
            entry={"requested_seconds":t}
            try:
                with extract(ffmpeg,fd,path,index,t,vw,vh,deadline,Image) as frame:
                    if geometry is None:geometry=frame.size
                    if geometry!=frame.size:raise ReviewError("frame_geometry_changed")
                    entry.update(measure(frame,luma,min_coverage))
                    entry["status"]="measured"
            except ReviewError as exc:
                failed=True;unavailable|=exc.unavailable
                entry.update(status="unavailable" if exc.unavailable else "failed",reason=exc.reason)
            report["frames"].append(entry)
        after=os.fstat(fd)
        if (before.st_size,before.st_mtime_ns,before.st_ctime_ns)!=(after.st_size,after.st_mtime_ns,after.st_ctime_ns):
            raise ReviewError("video_changed_during_review")
        if time.monotonic()>deadline:raise ReviewError("total_decode_timeout")
        report["candidate_sample_runs"]=runs(report["frames"])
        report["summary"]={"requested_samples":len(times),"measured_samples":sum(e["status"]=="measured" for e in report["frames"]),"candidate_samples":sum(e.get("candidate") is True for e in report["frames"])}
        if failed:
            report["status"]="unavailable" if unavailable else "invalid"
            report["reason"]="one_or_more_samples_incomplete"
            return 2,report
        flagged=bool(report["candidate_sample_runs"])
        report["status"]="review" if flagged else "complete"
        report["reason"]="near_black_sample_run_candidate" if flagged else "no_candidate_in_selected_samples"
        return (1 if flagged else 0),report
    except ReviewError as exc:
        report["status"]="unavailable" if exc.unavailable else "invalid";report["reason"]=exc.reason
        return 2,report
    except (OSError,ValueError,OverflowError):
        report["status"]="invalid";report["reason"]="local_frame_analysis_failed"
        return 2,report
    finally:
        if fd is not None:os.close(fd)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",required=True);p.add_argument("--video",required=True)
    p.add_argument("--start",type=float,required=True);p.add_argument("--end",type=float,required=True)
    p.add_argument("--step",type=float,required=True);p.add_argument("--luma",type=int,required=True)
    p.add_argument("--min-coverage",type=float,required=True)
    a=p.parse_args(argv);code,result=review(a.root,a.video,a.start,a.end,a.step,a.luma,a.min_coverage)
    print(json.dumps(result,indent=2,sort_keys=True,allow_nan=False));return code
if __name__=="__main__":sys.exit(main())
