#!/usr/bin/env python3
"""Offline candidate raster grid blocking screen of one local MP4."""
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


def validate(times, block_size, phase_x, phase_y, min_ratio, min_boundary):
    if not 1 <= len(times) <= 20 or any(type(t) not in (int, float) or not math.isfinite(t) or not 0 <= t <= MAX_DURATION for t in times):
        raise ReviewError("invalid_sample_times")
    if any(b - a < .001 - 1e-12 for a, b in zip(times, times[1:])):
        raise ReviewError("sample_times_not_distinct_milliseconds")
    if type(block_size) is not int or not 4<=block_size<=64:
        raise ReviewError("invalid_block_size")
    if any(type(x) is not int or not 0<=x<block_size for x in (phase_x,phase_y)):
        raise ReviewError("invalid_grid_phase")
    if not math.isfinite(min_ratio) or not 1<=min_ratio<=100 or not math.isfinite(min_boundary) or not 0<min_boundary<=255:
        raise ReviewError("invalid_boundary_thresholds")


def screen(frame,block_size,phase_x,phase_y,min_ratio,min_boundary):
    w,h=frame.size
    if min(w,h)<3*block_size:
        raise ReviewError("frame_too_small_for_grid")
    with frame.convert("L") as gray:
        pix=gray.tobytes()
    stats={}
    flags=[]
    for axis,dim,cross,phase in (("vertical",w,h,phase_x),("horizontal",h,w,phase_y)):
        boundary=interior=bn=inn=0
        # Compare adjacent pixels across declared block boundaries and nearby
        # interior pairs exactly one pixel on either side. Exclude outer raster edge.
        for a in range(2,dim-1):
            mod=(a-phase)%block_size
            if mod not in (0,1,block_size-1): continue
            for b in range(cross):
                i=b*w+a if axis=="vertical" else a*w+b
                j=i-1 if axis=="vertical" else i-w
                d=abs(pix[i]-pix[j])
                if mod==0:boundary+=d;bn+=1
                else:interior+=d;inn+=1
        if not bn or not inn:raise ReviewError("insufficient_grid_samples")
        bmean=boundary/bn; imean=interior/inn
        ratio=bmean/imean if imean>0 else None
        candidate=bmean>=min_boundary and (ratio is None or ratio>=min_ratio)
        if candidate:flags.append(axis+"_grid_boundary_candidate")
        stats[axis]={"boundary_pairs":bn,"interior_pairs":inn,"mean_boundary_difference":round(bmean,8),
                     "mean_interior_difference":round(imean,8),"boundary_to_interior_ratio":round(ratio,8) if ratio is not None else None,
                     "zero_interior_mean":imean==0,"candidate":candidate}
    return {"width":w,"height":h,"axes":stats,"flags":flags}


def review(root, video, times, block_size, phase_x, phase_y, min_ratio, min_boundary):
    fd = None
    report = {"status":"invalid","frames":[]}
    try:
        validate(times, block_size, phase_x, phase_y, min_ratio, min_boundary)
        ffmpeg, ffprobe = shutil.which("ffmpeg"), shutil.which("ffprobe")
        if not ffmpeg or not ffprobe:
            raise ReviewError("ffmpeg_or_ffprobe_unavailable",True)
        try:
            from PIL import Image
        except ImportError:
            raise ReviewError("pillow_unavailable",True)
        deadline = time.monotonic()+TOTAL_TIMEOUT
        fd,path,before = open_video(root,video)
        vw,vh,duration,index=probe(ffprobe,fd,path,deadline)
        report["media"]={"encoded_width":vw,"encoded_height":vh,"duration_seconds":duration}
        report["thresholds"]={"block_size_pixels":block_size,"phase_x":phase_x,"phase_y":phase_y,"min_boundary_to_interior_ratio":min_ratio,"min_mean_boundary_difference":min_boundary}
        if any(t >= duration-.05 for t in times):
            raise ReviewError("sample_outside_video_duration")
        display_size=None
        failures=False
        unavailable=False
        flagged=0
        for requested in times:
            entry={"requested_seconds":requested}
            frame=None
            try:
                frame=extract(ffmpeg,fd,path,index,requested,vw,vh,deadline,Image)
                if display_size is None:
                    display_size=frame.size
                elif display_size != frame.size:
                    raise ReviewError("frame_geometry_changed")
                details=screen(frame,block_size, phase_x, phase_y, min_ratio, min_boundary)
                flagged += bool(details["flags"])
                entry.update(details)
                entry["status"]="review" if details["flags"] else "measured"
            except ReviewError as exc:
                failures=True
                unavailable |= exc.unavailable
                entry["status"]="unavailable" if exc.unavailable else "failed"
                entry["reason"]=exc.reason
            finally:
                if frame is not None: frame.close()
            report["frames"].append(entry)
        after=os.fstat(fd)
        if (before.st_size,before.st_mtime_ns,before.st_ctime_ns) != (after.st_size,after.st_mtime_ns,after.st_ctime_ns):
            raise ReviewError("video_changed_during_review")
        if time.monotonic()>deadline:
            raise ReviewError("total_decode_timeout")
        report["summary"]={"requested_frames":len(times),"measured_frames":sum(e["status"] in ("measured","review") for e in report["frames"]),"flagged_frames":flagged}
        if failures:
            report["status"]="unavailable" if unavailable else "invalid"
            report["reason"]="one_or_more_samples_incomplete"
            return 2,report
        report["status"]="review" if flagged else "complete"
        report["reason"]="grid_boundary_candidate" if flagged else "no_candidate_in_selected_frames"
        return (1 if flagged else 0),report
    except ReviewError as exc:
        report["status"]="unavailable" if exc.unavailable else "invalid"
        report["reason"]=exc.reason
        return 2,report
    except (OSError,ValueError,OverflowError):
        report["status"]="invalid"
        report["reason"]="local_frame_analysis_failed"
        return 2,report
    finally:
        if fd is not None: os.close(fd)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",required=True)
    p.add_argument("--video",required=True)
    p.add_argument("--times",nargs="+",type=float,required=True)
    p.add_argument("--block-size",type=int,required=True)
    p.add_argument("--phase-x",type=int,required=True)
    p.add_argument("--phase-y",type=int,required=True)
    p.add_argument("--min-ratio",type=float,required=True)
    p.add_argument("--min-boundary",type=float,required=True)
    a=p.parse_args(argv)
    code,result=review(a.root,a.video,a.times,a.block_size,a.phase_x,a.phase_y,a.min_ratio,a.min_boundary)
    print(json.dumps(result,indent=2,sort_keys=True,allow_nan=False))
    return code
if __name__=="__main__":
    sys.exit(main())
