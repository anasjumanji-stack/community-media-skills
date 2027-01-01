#!/usr/bin/env python3
"""Read-only descriptive actual decoded video PTS dwell distribution of one local MP4."""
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


def parse_frames(raw):
    try:frames=json.loads(raw)["frames"]
    except (KeyError,TypeError,ValueError,json.JSONDecodeError):raise ReviewError("invalid_frame_timestamp_output")
    if type(frames) is not list or not frames or len(frames)>MAX_FRAMES:
        raise ReviewError("empty_or_excessive_frame_timestamp_count")
    def integer(v):
        if v in (None,"N/A"):return None
        if type(v) is str and re.fullmatch(r"-?[0-9]{1,19}",v):v=int(v)
        if type(v) is not int or abs(v)>MAX_PTS:raise ReviewError("invalid_frame_timestamp_value")
        return v
    out=[]
    for f in frames:
        if type(f) is not dict:raise ReviewError("invalid_frame_timestamp_output")
        out.append({"pts":integer(f.get("pts")),"duration":integer(f.get("duration")),"pkt_duration":integer(f.get("pkt_duration"))})
    return out

def extract(ffprobe,fd,path,stream_index):
    args=ffprobe_base(ffprobe)+["-select_streams",str(stream_index),"-show_frames","-show_entries",
                               "frame=pts,duration,pkt_duration","-of","json","-i",path]
    return parse_frames(bounded_local(args,fd,MAX_FRAME_BYTES,FRAMES_TIMEOUT))

def show(v):return round(float(v),9)

def summarize(frames,meta,width,bins,longest_count):
    if not 1<=len(frames)<=MAX_FRAMES:raise ReviewError("empty_or_excessive_frame_timestamp_count")
    tb=Fraction(meta["time_base"])
    dwell=[];missing=duplicates=reverse=0;seen=set()
    for i,row in enumerate(frames):
        p=row["pts"]
        if p is None:missing+=1
        elif p in seen:duplicates+=1
        else:seen.add(p)
        if i+1<len(frames) and p is not None and frames[i+1]["pts"] is not None:
            q=frames[i+1]["pts"];delta=(q-p)*tb*1000
            if delta>0:dwell.append((delta,i,p,q))
            elif delta<0:reverse+=1
    hist=[0]*(bins+1)
    for delta,*_ in dwell:hist[min(bins,delta//width)]+=1
    n=len(dwell)
    intervals=[{"start_inclusive_ms":show(width*i),"end_exclusive_ms":show(width*(i+1)) if i<bins else None,
                "count":count,"fraction":round(count/n,9) if n else None} for i,count in enumerate(hist)]
    sd=sorted(dwell)
    def quantile(p):return show(sd[max(0,math.ceil(p*n)-1)][0]) if n else None
    longest=[]
    for d,i,p,q in sorted(dwell,key=lambda e:(-e[0],e[1]))[:longest_count]:
        longest.append({"frame_index":i,"pts":p,"next_pts":q,"presentation_time_seconds":show(p*tb),"next_presentation_time_seconds":show(q*tb),"observed_dwell_ms":show(d)})
    last=frames[-1]
    fields={k:show(last[k]*tb*1000) if last[k] is not None and last[k]>0 else None for k in ("duration","pkt_duration")}
    flags=[]
    if missing or duplicates or reverse:flags.append("incomplete_or_nonmonotonic_pts")
    if not n:flags.append("insufficient_positive_intervals")
    if meta.get("declared_frame_count") is not None and meta["declared_frame_count"]!=len(frames):flags.append("declared_frame_count_differs")
    if n!=len(frames)-1:flags.append("not_all_adjacent_intervals_measured")
    return (1 if flags else 0),{
        "status":"review" if flags else "complete","reason":"timestamp_limits_require_review" if flags else "descriptive_distribution_complete_except_terminal_frame",
        "media":meta,"decoded_frame_count":len(frames),"measured_nonterminal_positive_intervals":n,
        "missing_pts_frames":missing,"duplicate_pts_frames":duplicates,"reverse_adjacent_intervals":reverse,
        "histogram_bin_width_ms":show(width),"histogram":intervals,
        "summary_ms":{"min":show(sd[0][0]) if n else None,"p50":quantile(.50),"p90":quantile(.90),"p95":quantile(.95),"p99":quantile(.99),
                      "max":show(sd[-1][0]) if n else None,"mean":show(sum((d[0] for d in dwell),Fraction(0))/n) if n else None},
        "longest_observed_intervals":longest,
        "terminal_frame":{"pts":last["pts"],"observed_pts_dwell_ms":None,"separate_decoded_duration_fields_ms":fields},
        "flags":flags,"limitations":["Adjacent positive decoded PTS differences are presentation dwell proxies, not unique artwork or internal motion.",
                                        "Terminal actual PTS dwell cannot be observed; duration fields shown separately, not used in histogram.",
                                        "No expected cadence, VFR defect or visual-quality judgment. Missing/nonmonotonic intervals excluded, not bridged."]}

def review(root,video,bin_ms,bins,longest_count):
    fd=None
    try:
        width=rational(bin_ms,"invalid_histogram_bin_ms",Fraction(1,1000),Fraction(600000))
        if type(bins) is not int or not 1<=bins<=200 or type(longest_count) is not int or not 1<=longest_count<=30:
            raise ReviewError("invalid_bins_or_longest_count")
        ffprobe=shutil.which("ffprobe")
        if not ffprobe:raise ReviewError("ffprobe_unavailable",True)
        fd,path,before=open_video(root,video)
        meta=probe(ffprobe,fd,path);frames=extract(ffprobe,fd,path,meta["stream_index"])
        after=os.fstat(fd)
        if (before.st_size,before.st_mtime_ns,before.st_ctime_ns)!=(after.st_size,after.st_mtime_ns,after.st_ctime_ns):raise ReviewError("video_changed_during_review")
        return summarize(frames,meta,width,bins,longest_count)
    except ReviewError as exc:return 2,{"status":"unavailable" if exc.unavailable else "invalid","reason":exc.reason}
    except (OSError,ValueError,OverflowError):return 2,{"status":"invalid","reason":"local_timestamp_summary_failed"}
    finally:
        if fd is not None:os.close(fd)

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",required=True);p.add_argument("--video",required=True);p.add_argument("--bin-ms",required=True)
    p.add_argument("--bins",type=int,required=True);p.add_argument("--longest-count",type=int,required=True)
    a=p.parse_args(argv);code,result=review(a.root,a.video,a.bin_ms,a.bins,a.longest_count)
    print(json.dumps(result,indent=2,sort_keys=True,allow_nan=False));return code
if __name__=="__main__":sys.exit(main())
