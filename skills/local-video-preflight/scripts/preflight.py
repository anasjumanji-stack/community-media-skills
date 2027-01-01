#!/usr/bin/env python3
"""Local read-only media gate. Technical success is not publication approval."""
import argparse
import array
import hashlib
import json
import math
import subprocess
import sys
from pathlib import Path

MAX_SECONDS = 1800
MAX_FILE_BYTES = 2 * 1024**3
PCM_RATE = 16000


def has_symlink_component(path):
    absolute = path.absolute()
    return any(part.is_symlink() for part in (absolute, *absolute.parents))


def command(args, timeout=180):
    return subprocess.run(args, check=True, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, timeout=timeout).stdout


def sha256_file(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def container_args(path):
    suffix = path.suffix.lower()
    if suffix in (".mp4", ".mov"):
        return ["-f", "mov", "-enable_drefs", "0", "-use_absolute_path", "0"]
    if suffix == ".wav":
        return ["-f", "wav"]
    if suffix == ".mp3":
        return ["-f", "mp3"]
    raise ValueError("unsupported container suffix")


def probe(path):
    return json.loads(command(["ffprobe", "-v", "error", "-protocol_whitelist",
                               "file,pipe", *container_args(path), "-show_streams",
                               "-show_format", "-of", "json", str(path)]))


def number(value):
    try:
        n = float(value)
        return n if math.isfinite(n) else None
    except (TypeError, ValueError):
        return None


def rate(value):
    try:
        n, d = value.split("/")
        return float(n) / float(d) if float(d) > 0 else None
    except (ValueError, AttributeError, ZeroDivisionError):
        return None


def pcm(path):
    data = command(["ffmpeg", "-v", "error", "-xerror", "-nostdin",
                    "-protocol_whitelist", "file,pipe", *container_args(path), "-i", str(path),
                    "-map", "0:a:0", "-vn", "-t", str(MAX_SECONDS + 1), "-ar", str(PCM_RATE), "-ac", "1",
                    "-f", "s16le", "-"], timeout=180)
    samples = array.array("h")
    samples.frombytes(data)
    if len(samples) > PCM_RATE * MAX_SECONDS:
        raise ValueError("decoded audio exceeds duration cap")
    if sys.byteorder != "little":
        samples.byteswap()
    return samples


def onset(samples, threshold=-35):
    step = PCM_RATE // 50
    for start in range(0, len(samples) - step + 1, step):
        block = samples[start:start + step]
        mean_square = sum(x*x for x in block) / (step * 32768**2)
        db = 10 * math.log10(max(mean_square, 1e-15))
        if db >= threshold:
            return round(start / PCM_RATE, 4)
    return None


def correlation(left, right):
    """Normalized zero-lag waveform correlation, not proof of original rights or fidelity."""
    n = min(len(left), len(right))
    if n < PCM_RATE // 50:
        return None
    sa = sb = saa = sbb = sab = 0
    for a, b in zip(left[:n], right[:n]):
        sa += a
        sb += b
        saa += a*a
        sbb += b*b
        sab += a*b
    den = math.sqrt(max(0, n*saa-sa*sa) * max(0, n*sbb-sb*sb))
    return (n*sab-sa*sb) / den if den else None


def audio_reference_report(out, reference):
    n = min(len(out), len(reference))
    tail_start = max(0, len(reference) - 2 * PCM_RATE)
    corr = correlation(out[:n], reference[:n])
    tail = correlation(out[tail_start:n], reference[tail_start:n])
    complete = len(out) >= len(reference) - PCM_RATE // 100
    return {"reference_seconds": len(reference) / PCM_RATE,
            "output_seconds": len(out) / PCM_RATE,
            "zero_lag_mono_correlation": corr,
            "last_two_seconds_correlation": tail,
            "reference_length_present": complete,
            "screen_pass": bool(complete and corr is not None and corr >= .98
                                and tail is not None and tail >= .95)}


def inspect(path, *, width=None, height=None, min_seconds=None,
            max_seconds=None, min_fps=None, max_onset=None, reference=None):
    result = {"technical_status": "FAIL", "publication_status": "NOT_ASSESSED",
              "errors": []}
    errors = result["errors"]
    try:
        path = Path(path)
        if path.suffix.lower() not in (".mp4", ".mov") or not path.is_file() or has_symlink_component(path):
            raise ValueError("input must be a regular local file, not a symbolic link")
        # Absolute local path goes only to local FFmpeg; it is never included in JSON output.
        path = path.resolve()
        if path.stat().st_size > MAX_FILE_BYTES:
            raise ValueError("file exceeds size cap")
        metadata = probe(path)
        streams = metadata.get("streams", [])
        videos = [s for s in streams if s.get("codec_type") == "video"
                  and not s.get("disposition", {}).get("attached_pic", 0)]
        audios = [s for s in streams if s.get("codec_type") == "audio"]
        duration = number(metadata.get("format", {}).get("duration"))
        if duration is None or not 0 < duration <= MAX_SECONDS:
            raise ValueError("missing or unsupported media duration")
        result["sha256"] = sha256_file(path)
        result["duration_seconds"] = duration
        result["bytes"] = path.stat().st_size
        if len(videos) != 1:
            errors.append("Expected exactly one non-attached video stream.")
        if len(audios) != 1:
            errors.append("Expected exactly one audio stream.")
        v = videos[0] if videos else {}
        a = audios[0] if audios else {}
        fps = rate(v.get("avg_frame_rate", "0/0"))
        result["video"] = {"codec": v.get("codec_name"), "width": v.get("width"),
                           "height": v.get("height"), "fps": fps,
                           "pixel_format": v.get("pix_fmt")}
        result["audio"] = {"codec": a.get("codec_name"),
                           "channels": a.get("channels")}
        if v.get("codec_name") != "h264":
            errors.append("Expected H.264 video.")
        if a.get("codec_name") != "aac":
            errors.append("Expected AAC audio.")
        if width is not None and v.get("width") != width:
            errors.append("Unexpected width.")
        if height is not None and v.get("height") != height:
            errors.append("Unexpected height.")
        if min_seconds is not None and duration < min_seconds:
            errors.append("Duration below declared minimum.")
        if max_seconds is not None and duration > max_seconds:
            errors.append("Duration above declared maximum.")
        if min_fps is not None and (fps is None or fps < min_fps):
            errors.append("Frame rate below declared minimum.")
        try:
            command(["ffmpeg", "-v", "error", "-xerror", "-nostdin",
                     "-protocol_whitelist", "file,pipe", "-threads", "1",
                     *container_args(path), "-i", str(path), "-map", "0:V:0", "-map", "0:a?",
                     "-f", "null", "-"], timeout=180)
            result["full_decode_passed"] = True
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
            result["full_decode_passed"] = False
            errors.append("Full decode failed or timed out.")
        if audios:
            samples = pcm(path)
            result["audio"]["onset_20ms_rms_minus35_dbfs_seconds"] = onset(samples)
            if max_onset is not None:
                first = result["audio"]["onset_20ms_rms_minus35_dbfs_seconds"]
                if first is None or first > max_onset:
                    errors.append("Audio onset is later than declared maximum or absent.")
            if reference is not None:
                ref = Path(reference)
                if ref.suffix.lower() not in (".wav", ".mp3") or not ref.is_file() or has_symlink_component(ref):
                    raise ValueError("reference must be a regular local file")
                if ref.stat().st_size > MAX_FILE_BYTES:
                    raise ValueError("reference exceeds size cap")
                ref_meta = probe(ref.resolve())
                rd = number(ref_meta.get("format", {}).get("duration"))
                if rd is None or not 0 < rd <= MAX_SECONDS:
                    raise ValueError("reference duration unsupported")
                source = pcm(ref.resolve())
                result["reference_audio"] = audio_reference_report(samples, source)
                if not result["reference_audio"]["screen_pass"]:
                    errors.append("Reference audio screening failed.")
        elif reference is not None:
            errors.append("Reference audio was supplied but media has no audio.")
    except (ValueError, OSError, subprocess.SubprocessError, KeyError, TypeError) as exc:
        # Never expose stderr, source path, tags, or private metadata in a report.
        errors.append(f"Inspection could not complete ({type(exc).__name__}).")
    if not errors:
        result["technical_status"] = "PASS"
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("video", type=Path)
    p.add_argument("--width", type=int)
    p.add_argument("--height", type=int)
    p.add_argument("--min-seconds", type=float)
    p.add_argument("--max-seconds", type=float)
    p.add_argument("--min-fps", type=float)
    p.add_argument("--max-onset", type=float)
    p.add_argument("--reference", type=Path)
    args = vars(p.parse_args())
    if any(value is not None and (not math.isfinite(value) or value <= 0)
           for key, value in args.items() if key not in ("video", "reference")):
        p.error("numeric limits must be finite and positive")
    if args["min_seconds"] and args["max_seconds"] and args["min_seconds"] > args["max_seconds"]:
        p.error("minimum duration exceeds maximum")
    video = args.pop("video")
    output = inspect(video, **args)
    print(json.dumps(output, indent=2, allow_nan=False))
    return 0 if output["technical_status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
