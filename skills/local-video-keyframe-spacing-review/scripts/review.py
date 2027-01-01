#!/usr/bin/env python3
"""Read-only actual video packet key-flag presentation spacing."""
import argparse
from fractions import Fraction
import json
import math
import os
from pathlib import Path
import re
import selectors
import shutil
import stat
import statistics
import subprocess
import sys
import time

MAX_FILE = 512 * 1024 * 1024
MAX_DURATION = 600
MAX_SIDE = 4096
MAX_PIXELS = 8_500_000
MAX_FRAMES = 36_000
MAX_PROBE_BYTES = 65_536
MAX_FRAME_BYTES = 8 * 1024 * 1024
MAX_ISSUES = 200
MAX_PTS = 10**18
PROBE_TIMEOUT = 15
FRAMES_TIMEOUT = 90


class ReviewError(Exception):
    def __init__(self, reason, unavailable=False):
        super().__init__(reason)
        self.reason = reason
        self.unavailable = unavailable


def rational(value, path, low, high):
    if type(value) is not str or len(value) > 24 or not re.fullmatch(
        r"[0-9]{1,9}(?:\.[0-9]{1,9}|/[0-9]{1,9})?", value
    ):
        raise ReviewError(path)
    try:
        x = Fraction(value)
    except (ValueError, ZeroDivisionError):
        raise ReviewError(path)
    if not low <= x <= high:
        raise ReviewError(path)
    return x


def thresholds(fps, tolerance):
    return (rational(fps, "invalid_expected_fps", Fraction(1, 10), Fraction(240)),
            rational(tolerance, "invalid_tolerance_ms", Fraction(0), Fraction(1000)))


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
                raise ReviewError("ffprobe_timeout")
            events = sel.select(remaining)
            if not events:
                raise ReviewError("ffprobe_timeout")
            for key, _ in events:
                if key.data == "stderr":
                    error = os.read(key.fileobj.fileno(), 4096)
                    if error:
                        raise ReviewError("ffprobe_reported_error")
                    sel.unregister(key.fileobj)
                    continue
                chunk = os.read(key.fileobj.fileno(), min(65_536, limit - len(data) + 1))
                if not chunk:
                    sel.unregister(key.fileobj)
                    continue
                data.extend(chunk)
                if len(data) > limit:
                    raise ReviewError("ffprobe_output_limit_exceeded")
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise ReviewError("ffprobe_timeout")
        try:
            code = proc.wait(timeout=remaining)
        except subprocess.TimeoutExpired:
            raise ReviewError("ffprobe_timeout")
        if code != 0:
            raise ReviewError("ffprobe_failed_or_incomplete")
        return bytes(data)
    except OSError:
        raise ReviewError("ffprobe_unavailable", True)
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


def ffprobe_base(ffprobe):
    return [ffprobe, "-v", "error", "-max_alloc", "67108864",
            "-protocol_whitelist", "file,pipe", "-f", "mov",
            "-enable_drefs", "0", "-use_absolute_path", "0", "-threads", "2"]


def parse_metadata(raw):
    try:
        obj = json.loads(raw)
        if "mp4" not in obj["format"]["format_name"].split(","):
            raise ValueError()
        streams = [s for s in obj["streams"]
                   if s.get("codec_type") == "video" and not s.get("disposition", {}).get("attached_pic", 0)]
        if len(streams) != 1:
            raise ReviewError("ambiguous_or_missing_video_stream")
        s = streams[0]
        w, h, index = int(s["width"]), int(s["height"]), int(s["index"])
        duration = float(s["duration"])
        time_base = Fraction(s["time_base"])
        if not 0 < time_base <= 1 or time_base.numerator > 10**9 or time_base.denominator > 10**9:
            raise ReviewError("invalid_stream_time_base")
        declared = s.get("nb_frames")
        if declared in (None, "N/A"):
            declared = None
        else:
            declared = int(declared)
            if declared < 0:
                raise ValueError()
    except (KeyError, TypeError, ValueError, ZeroDivisionError, json.JSONDecodeError):
        raise ReviewError("mp4_probe_failed")
    if (not 1 <= w <= MAX_SIDE or not 1 <= h <= MAX_SIDE or w * h > MAX_PIXELS
            or not math.isfinite(duration) or not 0 < duration <= MAX_DURATION or index < 0):
        raise ReviewError("media_bounds_exceeded")
    if declared is not None and declared > MAX_FRAMES:
        raise ReviewError("declared_frame_count_exceeds_limit")

    def metadata_rate(v):
        if isinstance(v, str) and len(v) <= 24 and re.fullmatch(r"[0-9]{1,10}/[0-9]{1,10}", v):
            return v
        return None
    return {"width": w, "height": h, "stream_index": index, "duration_seconds": duration,
            "time_base": str(time_base), "declared_frame_count": declared,
            "metadata_r_frame_rate": metadata_rate(s.get("r_frame_rate")),
            "metadata_avg_frame_rate": metadata_rate(s.get("avg_frame_rate"))}


def probe(ffprobe, fd, path):
    args = ffprobe_base(ffprobe) + [
        "-show_entries",
        "stream=index,codec_type,width,height,duration,time_base,r_frame_rate,avg_frame_rate,nb_frames:stream_disposition=attached_pic:format=format_name",
        "-of", "json", "-i", path]
    return parse_metadata(bounded_local(args, fd, MAX_PROBE_BYTES, PROBE_TIMEOUT))



def parse_packets(raw):
    try:rows=json.loads(raw)["packets"]
    except (KeyError,TypeError,ValueError,json.JSONDecodeError):raise ReviewError("invalid_packet_output")
    if type(rows) is not list or not rows or len(rows)>MAX_FRAMES:
        raise ReviewError("empty_or_excessive_packet_count")
    out=[]
    for row in rows:
        if type(row) is not dict:raise ReviewError("invalid_packet_output")
        v=row.get("pts")
        if v in (None,"N/A"):v=None
        elif type(v) is str and re.fullmatch(r"-?[0-9]{1,19}",v):v=int(v)
        if v is not None and (type(v) is not int or abs(v)>MAX_PTS):
            raise ReviewError("invalid_packet_pts")
        flags=row.get("flags")
        if flags in (None,"N/A"):flags=None
        elif type(flags) is not str or not 1<=len(flags)<=16:raise ReviewError("invalid_packet_flags")
        out.append((v,flags))
    return out


def extract(ffprobe,fd,path,index):
    args=ffprobe_base(ffprobe)+["-select_streams",str(index),"-show_packets","-show_entries",
                               "packet=pts,flags","-of","json","-i",path]
    return parse_packets(bounded_local(args,fd,MAX_FRAME_BYTES,FRAMES_TIMEOUT))


def show(v):return round(float(v),9)


def summarize(packets,meta,max_gap):
    if not packets:raise ReviewError("empty_or_excessive_packet_count")
    tb=Fraction(meta["time_base"])
    missing_flags=sum(f is None for p,f in packets)
    key_rows=[(i,p) for i,(p,f) in enumerate(packets) if f is not None and "K" in f]
    missing_key_pts=sum(p is None for i,p in key_rows)
    measured=sorted((p,i) for i,p in key_rows if p is not None)
    duplicates=len(measured)-len({p for p,i in measured})
    gaps=[]
    # Sort flagged packets by actual PTS; packet decode order may differ.
    for (p,i),(q,j) in zip(measured,measured[1:]):
        if q>p:gaps.append(((q-p)*tb,p,q,i,j))
    longest=sorted(gaps,key=lambda g:(-g[0],g[1]))
    gaps_over=sum(d>max_gap for d,*_ in gaps)
    flags=[]
    if missing_flags or missing_key_pts or duplicates:flags.append("packet_key_timestamp_limits")
    if len(measured)<2 or not gaps:flags.append("insufficient_key_packet_spacing")
    if gaps_over:flags.append("observed_key_packet_gap_above_max")
    def event(row):
        d,p,q,i,j=row
        return {"first_pts":p,"last_pts":q,"first_packet_index":i,"last_packet_index":j,
                "first_presentation_seconds":show(p*tb),"last_presentation_seconds":show(q*tb),"gap_seconds":show(d)}
    ds=[g[0] for g in gaps]
    # No fake terminal gap; only between observed key-flag packet times.
    return (1 if flags else 0),{"status":"review" if flags else "complete","reason":"spacing_review_required" if flags else "no_observed_gap_above_declared_max",
        "media":meta,"packet_count":len(packets),"key_flagged_packet_count":len(key_rows),"key_packets_with_pts":len(measured),
        "packets_missing_flags":missing_flags,"key_packets_missing_pts":missing_key_pts,"duplicate_key_pts":duplicates,
        "max_declared_gap_seconds":show(max_gap),"observed_positive_gaps":len(gaps),"gaps_above_max":gaps_over,
        "summary_gap_seconds":{"min":show(min(ds)) if ds else None,"median":show(statistics.median(ds)) if ds else None,
                               "mean":show(sum(ds,Fraction(0))/len(ds)) if ds else None,"max":show(max(ds)) if ds else None},
        "first_key_pts_seconds":show(measured[0][0]*tb) if measured else None,
        "last_key_pts_seconds":show(measured[-1][0]*tb) if measured else None,
        "longest_observed_gaps":[event(x) for x in longest[:20]],"flags":flags,
        "limitations":["Actual selected video packet K flag, not verified closed GOP/IDR or seekability.",
                        "Sorted by PTS; excludes beginning and ending spans outside observed flagged packets.",
                        "Unknown flagged packet timestamps may make measured gaps incomplete. No seek, GOP, encoder, or quality guarantee."]}


def review(root,video,max_gap_seconds):
    fd=None
    try:
        max_gap=rational(max_gap_seconds,"invalid_maximum_key_spacing",Fraction(1,1000),Fraction(MAX_DURATION))
        ffprobe=shutil.which("ffprobe")
        if not ffprobe:raise ReviewError("ffprobe_unavailable",True)
        fd,path,before=open_video(root,video);meta=probe(ffprobe,fd,path);rows=extract(ffprobe,fd,path,meta["stream_index"])
        after=os.fstat(fd)
        if (before.st_size,before.st_mtime_ns,before.st_ctime_ns)!=(after.st_size,after.st_mtime_ns,after.st_ctime_ns):
            raise ReviewError("video_changed_during_review")
        return summarize(rows,meta,max_gap)
    except ReviewError as exc:return 2,{"status":"unavailable" if exc.unavailable else "invalid","reason":exc.reason}
    except (OSError,ValueError,OverflowError):return 2,{"status":"invalid","reason":"local_key_packet_analysis_failed"}
    finally:
        if fd is not None:os.close(fd)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--root",required=True);p.add_argument("--video",required=True)
    p.add_argument("--max-gap-seconds",required=True)
    a=p.parse_args(argv);code,result=review(a.root,a.video,a.max_gap_seconds)
    print(json.dumps(result,indent=2,sort_keys=True,allow_nan=False));return code
if __name__=="__main__":sys.exit(main())
