#!/usr/bin/env python3
"""Offline actual-frame contact sheet from one explicit authorized local MP4."""
import argparse
import io
import json
import math
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import time

MAX_FILE = 512 * 1024 * 1024
MAX_DURATION = 600.0
MAX_SIDE = 4096
MAX_PIXELS = 8_500_000
MAX_FRAME_PNG = 40 * 1024 * 1024
MAX_SHEET_PIXELS = 6_000_000
MAX_SHEET_PNG = 24 * 1024 * 1024
COMMAND_TIMEOUT = 15.0
TOTAL_TIMEOUT = 120.0
GAP = 8
LABEL_H = 29
HEADER_H = 30


class SheetError(Exception):
    def __init__(self, reason, unavailable=False, requested_seconds=None):
        super().__init__(reason)
        self.reason = reason
        self.unavailable = unavailable
        self.requested_seconds = requested_seconds


def validate(times, columns, width, height):
    if not 2 <= len(times) <= 20 or any(type(t) not in (int, float) or not math.isfinite(t) or t < 0 or t > MAX_DURATION for t in times):
        raise SheetError("invalid_sample_times")
    if any(b - a < .001 - 1e-12 for a, b in zip(times, times[1:])):
        raise SheetError("sample_times_not_distinct_milliseconds")
    if type(columns) is not int or not 1 <= columns <= 5:
        raise SheetError("invalid_columns")
    if type(width) is not int or type(height) is not int or not 160 <= width <= 480 or not 160 <= height <= 480:
        raise SheetError("invalid_cell_dimensions")
    columns = min(columns, len(times))
    rows = (len(times) + columns - 1) // columns
    sw = GAP + columns * (width + GAP)
    sh = HEADER_H + GAP + rows * (height + LABEL_H + GAP)
    if sw * sh > MAX_SHEET_PIXELS:
        raise SheetError("sheet_pixel_limit")
    return columns, rows, sw, sh


def open_root(root):
    if os.name != "posix" or not hasattr(os, "O_NOFOLLOW") or not hasattr(os, "O_DIRECTORY"):
        raise SheetError("safe_local_descriptor_unavailable", True)
    p = Path(root)
    if ".." in p.parts:
        raise SheetError("invalid_root")
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    try:
        fd = os.open("/" if p.is_absolute() else ".", flags)
    except (OSError, ValueError):
        raise SheetError("invalid_or_symlink_root")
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
        raise SheetError("invalid_or_symlink_root")


def open_video(root, relative):
    relative = os.fspath(relative)
    p = Path(relative)
    if p.is_absolute() or not p.parts or any(part in ("", ".", "..") or part.startswith(".") for part in p.parts) or p.suffix.lower() != ".mp4" or "\\" in relative or ":" in relative:
        raise SheetError("invalid_relative_mp4_path")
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
            raise SheetError("not_regular_or_size_out_of_bounds")
        for container in ("/proc/self/fd", "/dev/fd"):
            path = f"{container}/{fd}"
            if os.path.exists(path):
                return fd, path, info
        raise SheetError("safe_local_descriptor_unavailable", True)
    except (OSError, ValueError):
        if fd is not None:
            os.close(fd)
        raise SheetError("invalid_or_symlink_video_path")
    except SheetError:
        if fd is not None:
            os.close(fd)
        raise
    finally:
        os.close(directory)


def run_local(args, fd, deadline):
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise SheetError("total_decode_timeout")
    try:
        os.lseek(fd, 0, os.SEEK_SET)
        return subprocess.run(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, check=False, pass_fds=(fd,),
                              timeout=min(COMMAND_TIMEOUT, remaining))
    except subprocess.TimeoutExpired:
        raise SheetError("local_decoder_timeout")
    except OSError:
        raise SheetError("local_decoder_unavailable", True)


def probe(ffprobe, fd, path, deadline):
    args = [ffprobe, "-v", "error", "-protocol_whitelist", "file,pipe",
            "-f", "mov", "-enable_drefs", "0", "-use_absolute_path", "0",
            "-show_entries",
            "stream=index,codec_type,width,height,duration:stream_disposition=attached_pic:format=format_name",
            "-of", "json", "-i", path]
    r = run_local(args, fd, deadline)
    if r.returncode or len(r.stdout) > 65536:
        raise SheetError("mp4_probe_failed")
    try:
        data = json.loads(r.stdout)
        if "mp4" not in data["format"]["format_name"].split(","):
            raise ValueError()
        streams = [s for s in data["streams"]
                   if s.get("codec_type") == "video" and not s.get("disposition", {}).get("attached_pic", 0)]
        if len(streams) != 1:
            raise SheetError("ambiguous_or_missing_video_stream")
        s = streams[0]
        width, height, duration, index = int(s["width"]), int(s["height"]), float(s["duration"]), int(s["index"])
    except (KeyError, TypeError, ValueError, json.JSONDecodeError):
        raise SheetError("mp4_probe_failed")
    if (not 1 <= width <= MAX_SIDE or not 1 <= height <= MAX_SIDE or
            width * height > MAX_PIXELS or not math.isfinite(duration) or not 0 < duration <= MAX_DURATION):
        raise SheetError("media_bounds_exceeded")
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
        r = run_local(args, fd, deadline)
    except SheetError as exc:
        raise SheetError(exc.reason, exc.unavailable, requested)
    if r.returncode or not 0 < len(r.stdout) <= MAX_FRAME_PNG:
        raise SheetError("frame_extraction_failed", requested_seconds=requested)
    try:
        with Image.open(io.BytesIO(r.stdout)) as image:
            if image.format != "PNG" or image.size not in {
                (encoded_width, encoded_height), (encoded_height, encoded_width)
            }:
                raise SheetError("unsupported_frame_geometry_or_orientation", requested_seconds=requested)
            if max(image.size) > MAX_SIDE or image.width * image.height > MAX_PIXELS:
                raise SheetError("decoded_frame_bounds_exceeded", requested_seconds=requested)
            image.load()
            return image.convert("RGB")
    except (OSError, ValueError, Image.DecompressionBombError):
        raise SheetError("frame_image_unreadable", requested_seconds=requested)


def make_sheet(root, video, times, columns=4, cell_w=240, cell_h=320):
    columns, rows, sw, sh = validate(times, columns, cell_w, cell_h)
    ffmpeg, ffprobe = shutil.which("ffmpeg"), shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:
        raise SheetError("ffmpeg_or_ffprobe_unavailable", True)
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        raise SheetError("pillow_unavailable", True)
    if not hasattr(Image, "Resampling"):
        raise SheetError("pillow_resampling_unavailable", True)
    deadline = time.monotonic() + TOTAL_TIMEOUT
    fd = None
    try:
        fd, path, before = open_video(root, video)
        vw, vh, duration, index = probe(ffprobe, fd, path, deadline)
        if any(t >= duration - .05 for t in times):
            raise SheetError("sample_outside_video_duration")
        sheet = Image.new("RGB", (sw, sh), (17, 22, 28))
        draw = ImageDraw.Draw(sheet)
        font = ImageFont.load_default()
        draw.text((GAP, 9), f"Local MP4 frame samples | {len(times)} requested times",
                  fill=(245, 245, 245), font=font)
        display_size = None
        for i, requested in enumerate(times):
            frame = extract(ffmpeg, fd, path, index, requested, vw, vh, deadline, Image)
            try:
                if display_size is None:
                    display_size = frame.size
                elif display_size != frame.size:
                    raise SheetError("frame_geometry_changed", requested_seconds=requested)
                # Pillow thumbnail preserves aspect ratio, including portrait video.
                # No crop, enlargement or invented padding content.
                frame.thumbnail((cell_w, cell_h), Image.Resampling.LANCZOS)
                x = GAP + (i % columns) * (cell_w + GAP)
                y = HEADER_H + GAP + (i // columns) * (cell_h + LABEL_H + GAP)
                draw.rectangle((x, y, x + cell_w - 1, y + cell_h - 1), fill=(28, 34, 41))
                sheet.paste(frame, (x + (cell_w - frame.width) // 2, y + (cell_h - frame.height) // 2))
                draw.rectangle((x, y + cell_h, x + cell_w - 1, y + cell_h + LABEL_H - 1),
                               fill=(40, 48, 58))
                draw.text((x + 6, y + cell_h + 7), f"{i+1:02d} | t={requested:.3f}s",
                          fill=(245, 245, 245), font=font)
            finally:
                frame.close()
        after = os.fstat(fd)
        if (before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (after.st_size, after.st_mtime_ns, after.st_ctime_ns):
            raise SheetError("video_changed_during_check")
        if time.monotonic() > deadline:
            raise SheetError("total_decode_timeout")
        buf = io.BytesIO()
        sheet.save(buf, format="PNG", compress_level=6)
        sheet.close()
        payload = buf.getvalue()
        if len(payload) > MAX_SHEET_PNG:
            raise SheetError("sheet_byte_limit")
        return payload
    finally:
        if fd is not None:
            os.close(fd)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", required=True)
    p.add_argument("--video", required=True)
    p.add_argument("--times", nargs="+", type=float, required=True)
    p.add_argument("--columns", type=int, default=4)
    p.add_argument("--cell-width", type=int, default=240)
    p.add_argument("--cell-height", type=int, default=320)
    a = p.parse_args(argv)
    try:
        if sys.stdout.isatty():
            raise SheetError("redirect_png_stdout")
        out = make_sheet(a.root, a.video, a.times, a.columns, a.cell_width, a.cell_height)
        sys.stdout.buffer.write(out)
        return 0
    except SheetError as exc:
        diag = {"status": "unavailable" if exc.unavailable else "failed", "reason": exc.reason}
        if exc.requested_seconds is not None:
            diag["requested_seconds"] = exc.requested_seconds
        print(json.dumps(diag, sort_keys=True), file=sys.stderr)
        return 2 if exc.unavailable else 1
    except (OSError, ValueError):
        print(json.dumps({"status": "failed", "reason": "local_sheet_operation_failed"}), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
