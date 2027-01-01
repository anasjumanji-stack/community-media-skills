#!/usr/bin/env python3
"""Read-only offline media aspect metadata review of one local MP4."""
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
import subprocess
import sys
import time

MAX_FILE = 512 * 1024 * 1024
MAX_DURATION = 600
MAX_SIDE = 16_384
MAX_PIXELS = 67_108_864
MAX_PROBE_BYTES = 65_536
PROBE_TIMEOUT = 15


class ReviewError(Exception):
    def __init__(self, reason, unavailable=False):
        super().__init__(reason)
        self.reason = reason
        self.unavailable = unavailable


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


def ratio(value):
    """Positive bounded rational from FFprobe or caller, no implicit square pixels."""
    if not isinstance(value, str) or len(value) > 30 or not re.fullmatch(r"[0-9]{1,9}[:/][0-9]{1,9}", value):
        return None
    a, b = (int(v) for v in re.split(r"[:/]", value))
    if not 1 <= a <= 10**8 or not 1 <= b <= 10**8:
        return None
    return Fraction(a, b)


def parameters(expected, tolerance):
    target = ratio(expected)
    if target is None:
        raise ReviewError("invalid_expected_ratio")
    if type(tolerance) is not str or not re.fullmatch(r"[0-9]{1,3}(?:\.[0-9]{1,6})?", tolerance):
        raise ReviewError("invalid_tolerance_percent")
    tol = Fraction(tolerance)
    if not 0 <= tol <= 100:
        raise ReviewError("invalid_tolerance_percent")
    return target, tol


def positive_dimension(value, required=True):
    if type(value) is not int or not 1 <= value <= MAX_SIDE:
        if required:
            raise ReviewError("media_bounds_exceeded")
        return None
    return value


def parse_metadata(raw):
    try:
        obj = json.loads(raw)
        if "mp4" not in obj["format"]["format_name"].split(","):
            raise ValueError()
        duration = float(obj["format"]["duration"])
        streams = [s for s in obj["streams"]
                   if s.get("codec_type") == "video" and not s.get("disposition", {}).get("attached_pic", 0)]
        if len(streams) != 1:
            raise ReviewError("ambiguous_or_missing_video_stream")
        s = streams[0]
        w, h = positive_dimension(s["width"]), positive_dimension(s["height"])
        if not math.isfinite(duration) or not 0 < duration <= MAX_DURATION or w * h > MAX_PIXELS:
            raise ReviewError("media_bounds_exceeded")
    except (KeyError, TypeError, ValueError, json.JSONDecodeError):
        raise ReviewError("mp4_probe_failed")
    return s, duration


def probe(ffprobe, fd, path):
    args = ffprobe_base(ffprobe) + [
        "-show_entries",
        "stream=index,codec_type,width,height,coded_width,coded_height,sample_aspect_ratio,display_aspect_ratio:stream_tags=rotate:stream_side_data=side_data_type,displaymatrix,rotation:stream_disposition=attached_pic:format=format_name,duration",
        "-of", "json", "-i", path]
    return parse_metadata(bounded_local(args, fd, MAX_PROBE_BYTES, PROBE_TIMEOUT))


def parse_rotation(value):
    # FFprobe commonly returns integer rotation; legacy tags return text.
    if type(value) is int:
        raw = str(value)
    elif type(value) is float and math.isfinite(value):
        raw = str(value)
    elif type(value) is str:
        raw = value
    else:
        return None
    if len(raw) > 24 or not re.fullmatch(r"[+-]?[0-9]{1,4}(?:\.[0-9]{1,6})?", raw):
        return None
    angle = Fraction(raw)
    if abs(angle) > 3600:
        return None
    return angle


def matrix_kind(value):
    """Recognize orthogonal unit right-angle matrices only. No ratio guess for other transforms."""
    if not isinstance(value, str) or len(value) > 1024:
        return None
    rows = []
    for line in value.splitlines():
        line = line.strip()
        if not line:
            continue
        m = re.fullmatch(r"[0-9a-fA-F]{1,12}:\s*(-?[0-9]{1,12})\s+(-?[0-9]{1,12})\s+(-?[0-9]{1,12})", line)
        if m is None:
            return None
        rows.append(tuple(int(x) for x in m.groups()))
    if len(rows) != 3:
        return None
    (a, b, u), (c, d, v), (tx, ty, w) = rows
    # ISO display matrix uses fixed-point 16.16 for the 2x2 and translation,
    # and 2.30 for perspective terms. Translations don't change axis ratio.
    if u != 0 or v != 0 or w != 1073741824:
        return None
    mapping = {
        (65536, 0, 0, 65536): 0,
        (0, -65536, 65536, 0): 90,
        (-65536, 0, 0, -65536): 180,
        (0, 65536, -65536, 0): 270,
    }
    return mapping.get((a, b, c, d))


def rotation_meta(s):
    flags = []
    tags = s.get("tags", {})
    side = s.get("side_data_list", [])
    if not isinstance(tags, dict) or not isinstance(side, list) or any(not isinstance(x, dict) for x in side):
        return {"source": "invalid", "rotation_degrees_mod_360": None,
                "axis_swap": None, "flags": ["malformed_rotation_metadata"]}
    tag_present = "rotate" in tags
    tag = parse_rotation(tags.get("rotate")) if tag_present else None
    if tag_present and tag is None:
        flags.append("invalid_legacy_rotation_tag")
    matrices = [d for d in side if d.get("side_data_type") == "Display Matrix"]
    if len(matrices) > 1:
        flags.append("multiple_display_matrices")
        return {"source": "display_matrix", "rotation_degrees_mod_360": None,
                "axis_swap": None, "flags": flags}
    if matrices:
        m = matrices[0]
        angle_present = "rotation" in m
        angle = parse_rotation(m.get("rotation")) if angle_present else None
        kind = matrix_kind(m.get("displaymatrix"))
        if angle_present and angle is None:
            flags.append("invalid_display_matrix_rotation")
        if kind is None:
            flags.append("unsupported_or_missing_display_matrix")
        if angle is not None and angle % 90 != 0:
            flags.append("non_right_angle_rotation")
        if tag is not None and tag % 90 != 0:
            flags.append("non_right_angle_legacy_rotation")
        if angle is not None and tag is not None and angle % 360 != tag % 360:
            flags.append("rotation_metadata_conflict")
        # Refuse inconsistent numeric rotation and actual matrix, even when
        # the conflicting rotations would happen to have the same display ratio.
        if kind is not None and angle is not None and kind != angle % 360:
            flags.append("rotation_matrix_angle_conflict")
        if kind is not None and angle is None and tag is not None and kind != tag % 360:
            flags.append("rotation_matrix_angle_conflict")
        inferred = angle % 360 if angle is not None else tag % 360 if tag is not None else kind
        return {"source": "display_matrix" + ("_and_legacy_tag" if tag_present else ""),
                "rotation_degrees_mod_360": float(inferred) if inferred is not None else None,
                "display_matrix_rotation_reported_degrees": float(angle) if angle is not None else None,
                "display_matrix_right_angle_degrees": kind,
                "legacy_rotation_tag_reported_degrees": float(tag) if tag is not None else None,
                "axis_swap": (kind in (90, 270)) if kind is not None and not flags else None,
                "flags": flags}
    if tag_present:
        if tag is not None and tag % 90 != 0:
            flags.append("non_right_angle_rotation")
        return {"source": "legacy_tag", "rotation_degrees_mod_360": float(tag % 360) if tag is not None else None,
                "legacy_rotation_tag_reported_degrees": float(tag) if tag is not None else None,
                "axis_swap": (tag % 360 in (90, 270)) if tag is not None and not flags else None,
                "flags": flags}
    return {"source": "not_reported", "rotation_degrees_mod_360": None, "axis_swap": False, "flags": []}


def rel_percent(actual, expected):
    return abs(actual - expected) / expected * 100


def ratio_display(r):
    return f"{r.numerator}:{r.denominator}" if r is not None else None


def analyze(s, duration, expected, tolerance):
    w, h = positive_dimension(s["width"]), positive_dimension(s["height"])
    coded_w = positive_dimension(s.get("coded_width"), False)
    coded_h = positive_dimension(s.get("coded_height"), False)
    raster = Fraction(w, h)
    sar = ratio(s.get("sample_aspect_ratio"))
    dar = ratio(s.get("display_aspect_ratio"))
    flags = []
    if sar is None:
        flags.append("sample_aspect_ratio_missing_or_invalid")
    if dar is None:
        flags.append("declared_display_aspect_ratio_missing_or_invalid")
    unrotated = raster * sar if sar is not None else None
    dar_error = rel_percent(dar, unrotated) if dar is not None and unrotated is not None else None
    if dar_error is not None and dar_error > tolerance:
        flags.append("declared_display_ratio_conflicts_with_raster_and_sar")
    rotation = rotation_meta(s)
    flags.extend(rotation["flags"])
    oriented = None
    if unrotated is not None and rotation["axis_swap"] is not None:
        oriented = 1 / unrotated if rotation["axis_swap"] else unrotated
    error = rel_percent(oriented, expected) if oriented is not None else None
    if error is None:
        flags.append("oriented_display_ratio_unresolved")
    elif error > tolerance:
        flags.append("oriented_display_ratio_outside_tolerance")
    return (1 if flags else 0), {
        "status": "review" if flags else "complete",
        "reason": "display_metadata_review_required" if flags else "declared_display_ratio_within_tolerance",
        "raster": {"width": w, "height": h, "coded_width": coded_w, "coded_height": coded_h,
                   "raster_ratio": ratio_display(raster), "container_duration_seconds": duration},
        "sample_aspect_ratio": ratio_display(sar),
        "declared_unrotated_display_aspect_ratio": ratio_display(dar),
        "computed_unrotated_display_aspect_ratio": ratio_display(unrotated),
        "declared_vs_computed_dar_relative_error_percent": round(float(dar_error), 9) if dar_error is not None else None,
        "rotation": rotation,
        "computed_oriented_display_aspect_ratio": ratio_display(oriented),
        "expected_display_aspect_ratio": ratio_display(expected),
        "relative_error_percent": round(float(error), 9) if error is not None else None,
        "tolerance_percent": float(tolerance),
        "flags": flags,
    }


def review(root, video, expected, tolerance):
    fd = None
    try:
        target, tol = parameters(expected, tolerance)
        ffprobe = shutil.which("ffprobe")
        if not ffprobe:
            raise ReviewError("ffprobe_unavailable", True)
        fd, path, before = open_video(root, video)
        stream, duration = probe(ffprobe, fd, path)
        after = os.fstat(fd)
        if (before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (after.st_size, after.st_mtime_ns, after.st_ctime_ns):
            raise ReviewError("video_changed_during_review")
        return analyze(stream, duration, target, tol)
    except ReviewError as exc:
        return 2, {"status": "unavailable" if exc.unavailable else "invalid", "reason": exc.reason}
    except (OSError, ValueError, OverflowError, RecursionError):
        return 2, {"status": "invalid", "reason": "local_aspect_probe_failed"}
    finally:
        if fd is not None:
            os.close(fd)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", required=True)
    p.add_argument("--video", required=True)
    p.add_argument("--expected-ratio", required=True, help="positive exact ratio e.g. 9:16")
    p.add_argument("--tolerance-percent", required=True)
    a = p.parse_args(argv)
    code, report = review(a.root, a.video, a.expected_ratio, a.tolerance_percent)
    print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False))
    return code


if __name__ == "__main__":
    sys.exit(main())
