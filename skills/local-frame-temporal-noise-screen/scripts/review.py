#!/usr/bin/env python3
"""local-frame-temporal-noise-screen of one local MP4."""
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


def validate(pairs,roi, min_delta, max_fraction, static_expected):
    if not 1<=len(pairs)<=10 or any(len(p)!=2 or any(type(t) not in (int,float) or not math.isfinite(t) or not 0<=t<=MAX_DURATION for t in p) or not .001-1e-12<=p[1]-p[0] for p in pairs):
        raise ReviewError("invalid_ordered_sample_pairs")
    if len(set(tuple(p) for p in pairs))!=len(pairs):
        raise ReviewError("duplicate_sample_pairs")
    if len(roi)!=4 or any(not math.isfinite(x) for x in roi) or not (0<=roi[0]<roi[2]<=1 and 0<=roi[1]<roi[3]<=1):
        raise ReviewError("invalid_normalized_roi")
    if any(p[1]-p[0]>.5+1e-12 for p in pairs):
        raise ReviewError("pair_interval_exceeds_half_second")
    if type(min_delta) is not int or not 1<=min_delta<=255 or not math.isfinite(max_fraction) or not 0<=max_fraction<=1:
        raise ReviewError("invalid_temporal_difference_threshold")
    if static_expected is not True:
        raise ReviewError("static_region_not_declared_exclude_from_noise_proxy")


def compare(a,b,roi,min_delta,max_fraction,static_expected):
    if static_expected is not True:
        raise ReviewError("static_region_not_declared_exclude_from_noise_proxy")
    if a.size!=b.size:raise ReviewError("frame_geometry_changed")
    w,h=a.size
    box=(math.ceil(roi[0]*w),math.ceil(roi[1]*h),math.floor(roi[2]*w),math.floor(roi[3]*h))
    if box[2]-box[0]<2 or box[3]-box[1]<2:raise ReviewError("roi_too_small")
    with a.crop(box) as ar,b.crop(box) as br:
        with ar.convert("L") as ga,br.convert("L") as gb:
            pa,pb=ga.tobytes(),gb.tobytes()
    n=len(pa);count=total=squares=signed=0
    for x,y in zip(pa,pb):
        d=y-x
        count+=abs(d)>=min_delta;total+=abs(d);squares+=d*d;signed+=d
    fraction=count/n
    return {"width":w,"height":h,"roi_pixels":box,"tested_pixels":n,
            "pixels_at_or_above_delta":count,"difference_fraction":fraction,
            "mean_absolute_luminance_difference":total/n,
            "rms_luminance_difference":math.sqrt(squares/n),
            "signed_mean_luminance_delta":signed/n,
            "flags":["temporal_difference_fraction_above_max"] if fraction>max_fraction else []}


def review(root,video,pairs,roi, min_delta, max_fraction, static_expected):
    fd=None
    report={"status":"invalid","pairs":[]}
    try:
        validate(pairs,roi, min_delta, max_fraction, static_expected)
        ffmpeg,ffprobe=shutil.which("ffmpeg"),shutil.which("ffprobe")
        if not ffmpeg or not ffprobe:raise ReviewError("ffmpeg_or_ffprobe_unavailable",True)
        try:from PIL import Image
        except ImportError:raise ReviewError("pillow_unavailable",True)
        deadline=time.monotonic()+TOTAL_TIMEOUT
        fd,path,before=open_video(root,video)
        vw,vh,duration,index=probe(ffprobe,fd,path,deadline)
        report["media"]={"encoded_width":vw,"encoded_height":vh,"duration_seconds":duration}
        report["thresholds"]={"roi_normalized":roi,"min_absolute_luminance_delta":min_delta,"max_difference_fraction":max_fraction,"user_declared_static_expected":static_expected}
        if any(t>=duration-.05 for p in pairs for t in p):
            raise ReviewError("sample_outside_video_duration")
        geometry=None;failed=False;unavailable=False;flagged=0
        for first,second in pairs:
            entry={"requested_seconds":[first,second]}
            try:
                with extract(ffmpeg,fd,path,index,first,vw,vh,deadline,Image) as a, extract(ffmpeg,fd,path,index,second,vw,vh,deadline,Image) as b:
                    if geometry is None:geometry=a.size
                    if geometry!=a.size or a.size!=b.size:raise ReviewError("frame_geometry_changed")
                    details=compare(a,b,roi, min_delta, max_fraction, static_expected)
                flagged+=bool(details["flags"])
                entry.update(details)
                entry["status"]="review" if details["flags"] else "measured"
            except ReviewError as exc:
                failed=True;unavailable|=exc.unavailable
                entry.update(status="unavailable" if exc.unavailable else "failed",reason=exc.reason)
            report["pairs"].append(entry)
        after=os.fstat(fd)
        if (before.st_size,before.st_mtime_ns,before.st_ctime_ns)!=(after.st_size,after.st_mtime_ns,after.st_ctime_ns):
            raise ReviewError("video_changed_during_review")
        if time.monotonic()>deadline:raise ReviewError("total_decode_timeout")
        report["summary"]={"requested_pairs":len(pairs),"measured_pairs":sum(e["status"] in ("review","measured") for e in report["pairs"]),"flagged_pairs":flagged}
        if failed:
            report["status"]="unavailable" if unavailable else "invalid"
            report["reason"]="one_or_more_pairs_incomplete"
            return 2,report
        report["status"]="review" if flagged else "complete"
        report["reason"]="temporal_difference_candidate" if flagged else "no_sample_pair_above_threshold"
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
    p.add_argument("--root",required=True)
    p.add_argument("--video",required=True)
    p.add_argument("--pair",nargs=2,type=float,action="append",required=True)
    p.add_argument("--roi",nargs=4,type=float,required=True)
    p.add_argument("--min-delta",type=int,required=True)
    p.add_argument("--max-fraction",type=float,required=True)
    p.add_argument("--static-expected",action="store_true",help="explicitly attest expected no motion in this ROI for every pair")
    a=p.parse_args(argv)
    code,result=review(a.root,a.video,a.pair,a.roi,a.min_delta,a.max_fraction,a.static_expected)
    print(json.dumps(result,indent=2,sort_keys=True,allow_nan=False))
    return code
if __name__=="__main__":
    sys.exit(main())
