#!/usr/bin/env python3
"""Sample local media to flag low-motion intervals and repeated samples for human review."""
import argparse
import hashlib
import json
import math
import subprocess
from pathlib import Path

SAMPLE_SIZE = 64
MAX_SECONDS = 1800
MAX_FILE_BYTES = 2 * 1024**3
MAX_SEGMENT_BYTES = 65536
MAX_SEGMENTS = 200
FRAME_BYTES = SAMPLE_SIZE * SAMPLE_SIZE


def has_symlink_component(path):
    absolute = path.absolute()
    return any(part.is_symlink() for part in (absolute, *absolute.parents))


def command(args):
    return subprocess.run(args, check=True, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, timeout=180).stdout


def media_duration(path):
    d = json.loads(command(["ffprobe", "-v", "error", "-protocol_whitelist", "file,pipe",
                            "-f", "mov", "-enable_drefs", "0", "-use_absolute_path", "0",
                            "-show_entries", "format=duration", "-of", "json", str(path)]))
    value = float(d["format"]["duration"])
    if not math.isfinite(value) or not 0 < value <= MAX_SECONDS:
        raise ValueError("unsupported duration")
    return value


def validate_segments(rows, duration):
    if rows is None:
        return [(0.0, duration)]
    if not isinstance(rows, list) or not rows or len(rows) > MAX_SEGMENTS:
        raise ValueError("segments must be a nonempty list")
    previous = 0.0
    output = []
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"start", "end"}:
            raise ValueError("each segment has exactly start and end")
        a, b = row["start"], row["end"]
        if isinstance(a, bool) or isinstance(b, bool) or not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
            raise ValueError("segment times must be numeric")
        a, b = float(a), float(b)
        if not all(map(math.isfinite, (a, b))) or not previous <= a < b <= duration + .04:
            raise ValueError("segments overlap or are outside media")
        output.append((a, min(b, duration)))
        previous = b
    return output


def sample(path, fps, crop):
    x, y, w, h = crop
    # Crop fractions remove known overlays if caller chooses; aspect ratio is irrelevant to this diagnostic.
    filt = (f"fps={fps},crop=w='trunc(iw*{w}/2)*2':h='trunc(ih*{h}/2)*2':"
            f"x='trunc(iw*{x}/2)*2':y='trunc(ih*{y}/2)*2',"
            f"scale={SAMPLE_SIZE}:{SAMPLE_SIZE},format=gray")
    raw = command(["ffmpeg", "-v", "error", "-xerror", "-nostdin",
                   "-protocol_whitelist", "file,pipe", "-threads", "1",
                   "-f", "mov", "-enable_drefs", "0", "-use_absolute_path", "0",
                   "-i", str(path), "-map", "0:V:0", "-an", "-t", str(MAX_SECONDS + 1), "-vf", filt,
                   "-f", "rawvideo", "-pix_fmt", "gray", "-"])
    if len(raw) > FRAME_BYTES * MAX_SECONDS * fps or len(raw) % FRAME_BYTES:
        raise ValueError("incomplete sample")
    return [raw[i:i+FRAME_BYTES] for i in range(0, len(raw), FRAME_BYTES)]


def difference(a, b):
    delta = [abs(x-y) for x, y in zip(a, b)]
    return sum(delta) / len(delta), sum(v > 18 for v in delta) / len(delta)


def contiguous_low(diffs, start_index, fps, threshold, minimum):
    spans = []
    run_start = None
    for i, value in enumerate([*diffs, math.inf]):
        if value <= threshold and run_start is None:
            run_start = i
        elif value > threshold and run_start is not None:
            length = (i-run_start)/fps
            if length >= minimum:
                spans.append({"start_seconds": round((start_index+run_start)/fps, 3),
                              "end_seconds": round((start_index+i)/fps, 3),
                              "duration_seconds": round(length, 3)})
            run_start = None
    return spans


def inspect(path, *, fps=4, crop=(.10, .20, .80, .65),
            threshold=.8, minimum=1.5, segments=None):
    out = {"diagnostic_status": "FAIL", "publication_status": "NOT_ASSESSED",
           "limitations": ["Sample differences cannot distinguish camera motion from object motion.",
                           "Matching sampled pixels cannot prove reused artwork or copyright status.",
                           "Always inspect actual action, composition, legibility, rights and final media."]}
    try:
        path = Path(path)
        if path.suffix.lower() not in (".mp4", ".mov") or not path.is_file() or has_symlink_component(path):
            raise ValueError("only regular local files are supported")
        if not isinstance(fps, int) or not 1 <= fps <= 8:
            raise ValueError("sample FPS must be 1 to 8")
        if len(crop) != 4 or any(not math.isfinite(x) for x in crop):
            raise ValueError("invalid crop")
        x,y,w,h = crop
        if not (0 <= x < 1 and 0 <= y < 1 and 0 < w <= 1-x+.00001 and 0 < h <= 1-y+.00001):
            raise ValueError("invalid crop")
        if not (math.isfinite(threshold) and math.isfinite(minimum)
                and 0 <= threshold <= 255 and minimum > 0):
            raise ValueError("invalid thresholds")
        path = path.resolve()
        if path.stat().st_size > MAX_FILE_BYTES:
            raise ValueError("file exceeds size cap")
        duration = media_duration(path)
        segments = validate_segments(segments, duration)
        frames = sample(path, fps, crop)
        if len(frames) < 2:
            raise ValueError("insufficient samples")
        hashes = [hashlib.sha256(frame).hexdigest() for frame in frames]
        reports = []
        for a,b in segments:
            start = max(0, math.ceil(a*fps))
            end = min(len(frames), math.ceil(b*fps))
            pairs = [difference(frames[i], frames[i+1]) for i in range(start, end-1)]
            ds = [p[0] for p in pairs]
            reports.append({"start_seconds": round(a,3), "end_seconds": round(b,3),
                            "samples": max(0,end-start),
                            "min_adjacent_delta": min(ds) if ds else None,
                            "max_adjacent_delta": max(ds) if ds else None,
                            "mean_adjacent_delta": sum(ds)/len(ds) if ds else None,
                            "max_fraction_changed_over_18_levels": max((p[1] for p in pairs),default=None),
                            "exact_repeated_samples": (end-start)-len(set(hashes[start:end])),
                            "low_motion_intervals": contiguous_low(ds,start,fps,threshold,minimum),
                            "insufficient_samples": len(ds) == 0})
        cut_candidates = []
        for a,_ in segments[1:]:
            i = min(len(frames)-1, max(1,round(a*fps)))
            d, changed = difference(frames[i-1],frames[i])
            cut_candidates.append({"boundary_seconds":a,"sample_delta":d,"fraction_changed":changed})
        seen = {}
        for i, hsh in enumerate(hashes):
            seen.setdefault(hsh, []).append(i)
        repeats = [{"first_seconds": ids[0]/fps, "occurrences":len(ids)}
                   for ids in seen.values() if len(ids)>1]
        out.update({"diagnostic_status":"REVIEW_REQUIRED","duration_seconds":duration,
                    "sample_fps":fps,"crop_normalized_xywh":list(crop),
                    "low_motion_threshold_mean_gray_delta":threshold,
                    "minimum_low_motion_seconds":minimum,"samples":len(frames),
                    "exact_repeated_sample_count":len(hashes)-len(seen),
                    "repeated_sample_groups":repeats[:100],"segments":reports,
                    "declared_boundary_samples":cut_candidates})
    except (ValueError,OSError,subprocess.SubprocessError,KeyError,TypeError,OverflowError) as exc:
        out["error"] = f"Diagnostic could not complete ({type(exc).__name__})."
    return out


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("video",type=Path)
    p.add_argument("--sample-fps",type=int,default=4)
    p.add_argument("--crop",nargs=4,type=float,default=(.10,.20,.80,.65))
    p.add_argument("--low-motion-threshold",type=float,default=.8)
    p.add_argument("--min-low-motion-seconds",type=float,default=1.5)
    p.add_argument("--segments",type=Path,help="local JSON list of declared shot boundaries")
    a=p.parse_args()
    try:
        if a.segments and (not a.segments.is_file() or has_symlink_component(a.segments) or a.segments.stat().st_size > MAX_SEGMENT_BYTES):
            raise ValueError("segment list exceeds limits")
        segments=json.loads(a.segments.read_text(encoding="utf-8")) if a.segments else None
    except (OSError,ValueError):
        print(json.dumps({"diagnostic_status":"FAIL","error":"Could not read segment list.","publication_status":"NOT_ASSESSED"}))
        return 1
    result=inspect(a.video,fps=a.sample_fps,crop=tuple(a.crop),
                   threshold=a.low_motion_threshold,minimum=a.min_low_motion_seconds,segments=segments)
    print(json.dumps(result,indent=2,allow_nan=False))
    return int(result["diagnostic_status"]=="FAIL")


if __name__=="__main__":
    raise SystemExit(main())
