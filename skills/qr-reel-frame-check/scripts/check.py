#!/usr/bin/env python3
"""Read-only, offline exact QR payload verification at three MP4 frame times."""
import argparse
import ipaddress
import json
import math
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
from urllib.parse import urlsplit

MAX_FILE = 512 * 1024 * 1024
MAX_DURATION = 600.0
MAX_SIDE = 4096
MAX_PIXELS = 8_500_000
MAX_PNG = 40 * 1024 * 1024
TIMEOUT = 20
TIMESTAMP_SPACING = 0.5


class CheckError(Exception):
    def __init__(self, reason, unavailable=False):
        super().__init__(reason)
        self.reason = reason
        self.unavailable = unavailable


def validate_url(value):
    """Validate syntax, not existence or DNS/public reachability."""
    if not isinstance(value, str) or not 1 <= len(value) <= 2048:
        raise CheckError("invalid_expected_url")
    if any(ch.isspace() or ord(ch) < 32 or ord(ch) == 127 for ch in value):
        raise CheckError("invalid_expected_url")
    # Backslash is interpreted inconsistently in browsers, URLs must be literal.
    if "\\" in value or not value.startswith("https://"):
        raise CheckError("invalid_expected_url")
    try:
        parsed = urlsplit(value)
        host = parsed.hostname
        port = parsed.port
    except ValueError:
        raise CheckError("invalid_expected_url")
    if parsed.scheme != "https" or not host or parsed.username is not None or parsed.password is not None:
        raise CheckError("invalid_expected_url")
    if port is not None and not 1 <= port <= 65535:
        raise CheckError("invalid_expected_url")
    host = host.rstrip(".").lower()
    try:
        addr = ipaddress.ip_address(host)
    except ValueError:
        try:
            dns = host.encode("idna").decode("ascii")
        except UnicodeError:
            raise CheckError("invalid_expected_url")
        labels = dns.split(".")
        if (len(labels) < 2 or len(dns) > 253 or any(
            not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
            for label in labels
        ) or labels[-1] in {"local", "localhost", "internal", "invalid", "test", "onion"}):
            raise CheckError("invalid_expected_url")
        # Reject ambiguous all-numeric domains that some clients treat as IP.
        if not any(ch.isalpha() for ch in labels[-1]):
            raise CheckError("invalid_expected_url")
    else:
        if not addr.is_global:
            raise CheckError("invalid_expected_url")
    return value


def validate_times(times):
    if len(times) != 3 or any(not math.isfinite(x) or x < 0 or x > MAX_DURATION for x in times):
        raise CheckError("invalid_sample_times")
    if any(b - a < TIMESTAMP_SPACING for a, b in zip(times, times[1:])):
        raise CheckError("sample_times_not_strictly_spaced")
    return tuple(times)


def _open_root(root):
    if os.name != "posix" or not hasattr(os, "O_NOFOLLOW") or not hasattr(os, "O_DIRECTORY"):
        raise CheckError("safe_local_descriptor_unavailable", True)
    p = Path(root)
    if ".." in p.parts:
        raise CheckError("invalid_root")
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    try:
        fd = os.open("/" if p.is_absolute() else ".", flags)
    except (OSError, ValueError):
        raise CheckError("invalid_or_symlink_root")
    parts = p.parts[1:] if p.is_absolute() else p.parts
    try:
        for part in parts:
            if part in (".", ""):
                continue
            new = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = new
        return fd
    except (OSError, ValueError):
        os.close(fd)
        raise CheckError("invalid_or_symlink_root")


def open_video(root, relative):
    relative = os.fspath(relative)
    p = Path(relative)
    if p.is_absolute() or not p.parts or any(
        part in ("", ".", "..") or part.startswith(".") for part in p.parts
    ) or p.suffix.lower() != ".mp4" or "\\" in relative or ":" in relative:
        raise CheckError("invalid_relative_mp4_path")
    fd = _open_root(root)
    video = None
    try:
        for part in p.parts[:-1]:
            new = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = new
        # Non-blocking open prevents hanging on a FIFO. Reject all nonregular files.
        video = os.open(p.parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
        info = os.fstat(video)
        if not stat.S_ISREG(info.st_mode) or not 1 <= info.st_size <= MAX_FILE:
            raise CheckError("not_regular_or_size_out_of_bounds")
        for container in ("/proc/self/fd", "/dev/fd"):
            path = f"{container}/{video}"
            if os.path.exists(path):
                return video, path, info
        raise CheckError("safe_local_descriptor_unavailable", True)
    except (OSError, ValueError):
        if video is not None:
            os.close(video)
        raise CheckError("invalid_or_symlink_video_path")
    except CheckError:
        if video is not None:
            os.close(video)
        raise
    finally:
        os.close(fd)


def run_local(args, fd):
    try:
        os.lseek(fd, 0, os.SEEK_SET)
        return subprocess.run(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, check=False, timeout=TIMEOUT,
                              pass_fds=(fd,))
    except subprocess.TimeoutExpired:
        raise CheckError("local_decoder_timeout")
    except OSError:
        raise CheckError("local_decoder_unavailable", True)


def probe(ffprobe, fd, path):
    # Force the MP4/MOV demuxer, disable external references and all network protocols.
    args = [ffprobe, "-v", "error", "-protocol_whitelist", "file,pipe",
            "-f", "mov", "-enable_drefs", "0", "-use_absolute_path", "0",
            "-show_entries",
            "stream=index,codec_type,width,height,duration:stream_disposition=attached_pic:format=format_name",
            "-of", "json", "-i", path]
    r = run_local(args, fd)
    if r.returncode or len(r.stdout) > 65536:
        raise CheckError("mp4_probe_failed")
    try:
        data = json.loads(r.stdout)
        if "mp4" not in data["format"]["format_name"].split(","):
            raise ValueError()
        streams = [s for s in data["streams"]
                   if s.get("codec_type") == "video" and not s.get("disposition", {}).get("attached_pic", 0)]
        if len(streams) != 1:
            raise CheckError("ambiguous_or_missing_video_stream")
        s = streams[0]
        width, height, duration, index = int(s["width"]), int(s["height"]), float(s["duration"]), int(s["index"])
    except (KeyError, TypeError, ValueError, json.JSONDecodeError):
        raise CheckError("mp4_probe_failed")
    if (not 1 <= width <= MAX_SIDE or not 1 <= height <= MAX_SIDE or
            width * height > MAX_PIXELS or not math.isfinite(duration) or not 0 < duration <= MAX_DURATION):
        raise CheckError("media_bounds_exceeded")
    return width, height, duration, index


def extract(ffmpeg, fd, path, index, time, width, height, cv2, np):
    # Accurate input seek, one decoded frame at or just after requested timestamp.
    args = [ffmpeg, "-nostdin", "-v", "error", "-max_alloc", "67108864",
            "-protocol_whitelist", "file,pipe", "-ss", f"{time:.6f}",
            "-f", "mov", "-enable_drefs", "0", "-use_absolute_path", "0",
            "-noautorotate", "-threads", "2", "-i", path,
            "-map", f"0:{index}", "-an", "-sn", "-dn", "-frames:v", "1",
            "-c:v", "png", "-threads", "1", "-f", "image2pipe", "pipe:1"]
    r = run_local(args, fd)
    if r.returncode or not 0 < len(r.stdout) <= MAX_PNG:
        raise CheckError("frame_extraction_failed")
    try:
        frame = cv2.imdecode(np.frombuffer(r.stdout, dtype=np.uint8), cv2.IMREAD_COLOR)
    except (cv2.error, ValueError):
        raise CheckError("frame_geometry_changed_or_unreadable")
    if frame is None or frame.shape[:2] != (height, width):
        raise CheckError("frame_geometry_changed_or_unreadable")
    return frame


def decode(frame, expected, cv2, np):
    """Do not expose or execute any decoded untrusted payload."""
    def another_code_after_mask(points):
        # Multi detection can miss a second smaller QR. Temporarily obscure
        # the already-found one in memory and independently look for another.
        polygon = np.asarray(points, dtype=np.float32).reshape(-1, 2)
        if polygon.shape != (4, 2) or not np.isfinite(polygon).all():
            raise ValueError("invalid QR geometry")
        center = polygon.mean(axis=0)
        expanded = np.rint(center + (polygon - center) * 1.18).astype(np.int32)
        masked = frame.copy()
        cv2.fillConvexPoly(masked, expanded, (255, 255, 255))
        d2 = cv2.QRCodeDetector()
        found_multi, multi_pts = d2.detectMulti(masked)
        if found_multi and multi_pts is not None and len(multi_pts):
            return True
        found_single, single_pts = d2.detect(masked)
        return bool(found_single and single_pts is not None and len(single_pts))

    try:
        detector = cv2.QRCodeDetector()
        found_multi, candidate_points = detector.detectMulti(frame)
        if found_multi and candidate_points is not None and len(candidate_points) > 1:
            return "ambiguous_multiple_qr"
        success, values, points, _ = detector.detectAndDecodeMulti(frame)
        if points is not None and len(points) > 1:
            return "ambiguous_multiple_qr"
        if points is not None and len(points) == 1:
            if not success or len(values) != 1 or not values[0]:
                return "qr_unreadable"
            if values[0] != expected:
                return "payload_mismatch"
            return "ambiguous_multiple_qr" if another_code_after_mask(points[0]) else "exact_match"
        # Some supported OpenCV builds fail multi detection for a lone code.
        # Fall back only when no multi QR points were reported.
        value, single_points, _ = detector.detectAndDecode(frame)
        if not value:
            return "qr_unreadable" if single_points is not None else "qr_not_detected"
        if value != expected:
            return "payload_mismatch"
        if single_points is None:
            return "qr_decode_failed"
        return "ambiguous_multiple_qr" if another_code_after_mask(single_points) else "exact_match"
    except (cv2.error, TypeError, ValueError):
        return "qr_decode_failed"


def check(root, video, expected, times):
    result = {"status": "failed", "frames": []}
    fd = None
    try:
        expected = validate_url(expected)
        times = validate_times(times)
        ffmpeg, ffprobe = shutil.which("ffmpeg"), shutil.which("ffprobe")
        if not ffmpeg or not ffprobe:
            raise CheckError("ffmpeg_or_ffprobe_unavailable", True)
        try:
            import cv2
            import numpy as np
        except ImportError:
            raise CheckError("qr_decoder_unavailable", True)
        if not hasattr(cv2, "QRCodeDetector") or not all(
                hasattr(cv2.QRCodeDetector, name) for name in ("detect", "detectMulti", "detectAndDecode", "detectAndDecodeMulti")):
            raise CheckError("qr_decoder_unavailable", True)
        fd, path, before = open_video(root, video)
        width, height, duration, index = probe(ffprobe, fd, path)
        result["media"] = {"width": width, "height": height, "duration_seconds": duration}
        if any(t >= duration - 0.05 for t in times):
            raise CheckError("sample_outside_video_duration")
        for t in times:
            entry = {"requested_seconds": t}
            try:
                frame = extract(ffmpeg, fd, path, index, t, width, height, cv2, np)
                entry["status"] = decode(frame, expected, cv2, np)
            except CheckError as exc:
                entry["status"] = exc.reason
                if exc.unavailable:
                    result["status"] = "unavailable"
            result["frames"].append(entry)
        after = os.fstat(fd)
        if (before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (
                after.st_size, after.st_mtime_ns, after.st_ctime_ns):
            raise CheckError("video_changed_during_check")
        if len(result["frames"]) == 3 and all(e["status"] == "exact_match" for e in result["frames"]):
            result["status"] = "passed"
        elif result["status"] != "unavailable":
            result["status"] = "failed"
        result["reason"] = "all_three_exact" if result["status"] == "passed" else "one_or_more_samples_failed"
    except CheckError as exc:
        result["status"] = "unavailable" if exc.unavailable else "failed"
        result["reason"] = exc.reason
    finally:
        if fd is not None:
            os.close(fd)
    code = 0 if result["status"] == "passed" else 2 if result["status"] == "unavailable" else 1
    return code, result


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", required=True, help="explicit authorized local project root")
    p.add_argument("--video", required=True, help="relative local MP4 within root")
    p.add_argument("--expected-url", required=True, help="literal expected HTTPS destination")
    p.add_argument("--times", nargs=3, type=float, required=True, help="three increasing seconds")
    a = p.parse_args(argv)
    code, result = check(a.root, a.video, a.expected_url, a.times)
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))
    return code


if __name__ == "__main__":
    sys.exit(main())
