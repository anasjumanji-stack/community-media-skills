"""Offline SubRip structural and cross-track timing audit."""
import argparse
import json
import math
import os
from pathlib import Path
import re
import stat
import sys

MAX_BYTES = 2 * 1024 * 1024
MAX_CUES = 10000
MAX_TRACKS = 8
MAX_LINE = 8192
MAX_MS = 100 * 60 * 60 * 1000
STAMP = r"([0-9]{2}):([0-5][0-9]):([0-5][0-9]),([0-9]{3})"
TIMING = re.compile(STAMP + r" --> " + STAMP)
MARKUP = re.compile(r"</?(?:b|i|u|s)>", re.IGNORECASE)


class InputError(ValueError):
    pass


def read_local(path):
    """Open a bounded ordinary local SRT; no path interpolation or subprocess."""
    path = Path(path)
    if path.suffix.lower() != ".srt":
        raise InputError("expected_srt")
    if ".." in path.parts:
        raise InputError("parent_traversal")
    absolute = Path(os.path.abspath(path))
    try:
        for component in (*reversed(absolute.parents), absolute):
            if component.is_symlink():
                raise InputError("symlink")
        info = absolute.stat()
        if not stat.S_ISREG(info.st_mode):
            raise InputError("not_regular")
        if info.st_size > MAX_BYTES:
            raise InputError("file_too_large")
        fd = os.open(absolute, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) |
                     getattr(os, "O_NONBLOCK", 0))
        with os.fdopen(fd, "rb") as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                raise InputError("not_regular")
            data = stream.read(MAX_BYTES + 1)
    except OSError:
        raise InputError("unreadable") from None
    if len(data) > MAX_BYTES:
        raise InputError("file_too_large")
    try:
        text = data.decode("utf-8-sig")
    except UnicodeError:
        raise InputError("invalid_utf8") from None
    if any(ord(char) < 32 and char not in "\r\n\t" for char in text):
        raise InputError("invalid_control_character")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    if any(len(line) > MAX_LINE for line in text.split("\n")):
        raise InputError("line_too_long")
    return text


def milliseconds(parts):
    h, m, s, ms = map(int, parts)
    return ((h * 60 + m) * 60 + s) * 1000 + ms


def parse(text):
    blocks = re.split(r"\n[ \t]*\n(?:[ \t]*\n)*", text.strip())
    if len(blocks) > MAX_CUES:
        raise InputError("too_many_cues")
    cues = []
    errors = []
    for pos, block in enumerate(blocks, 1):
        lines = block.splitlines()
        if len(lines) < 3:
            errors.append({"position": pos, "code": "incomplete_cue"})
            continue
        if not re.fullmatch(r"[0-9]{1,6}", lines[0].strip()):
            errors.append({"position": pos, "code": "invalid_index"})
            continue
        match = TIMING.fullmatch(lines[1].strip())
        if not match:
            errors.append({"position": pos, "code": "invalid_timestamp"})
            continue
        start, end = milliseconds(match.groups()[:4]), milliseconds(match.groups()[4:])
        cues.append((pos, int(lines[0]), start, end, lines[2:]))
    return cues, errors


def audit(path, *, min_ms=800, max_ms=7000, max_cps=20, max_line=42,
          media_ms=None):
    cues, errors = parse(read_local(path))
    warnings = []
    previous_start, furthest_end = -1, -1
    durations, speeds, line_lengths = [], [], []
    for pos, index, start, end, lines in cues:
        def error(code):
            errors.append({"position": pos, "code": code})
        def warning(code):
            warnings.append({"position": pos, "code": code})
        if index != pos:
            error("nonsequential_index")
        if end <= start:
            error("nonpositive_duration")
        if start < previous_start:
            error("nonmonotonic_start")
        if start < furthest_end:
            error("overlap")
        if media_ms is not None and end > media_ms:
            error("past_media_end")
        previous_start = start
        furthest_end = max(furthest_end, end)
        clean = [MARKUP.sub("", line) for line in lines]
        chars = sum(not char.isspace() for line in clean for char in line)
        line_length = max(map(len, clean), default=0)
        if not chars:
            error("empty_text")
        line_lengths.append(line_length)
        if line_length > max_line:
            warning("long_line")
        if len(lines) > 2:
            warning("many_lines")
        duration = end - start
        if duration > 0:
            durations.append(duration)
            cps = chars * 1000 / duration
            speeds.append(cps)
            if duration < min_ms:
                warning("short_cue")
            if duration > max_ms:
                warning("long_cue")
            if cps > max_cps:
                warning("high_reading_speed")
    if not cues:
        errors.append({"position": 0, "code": "no_valid_cues"})
    report = {
        "cue_count": len(cues), "errors": errors, "warnings": warnings,
        "metrics": {
            "min_duration_ms": min(durations, default=None),
            "max_duration_ms": max(durations, default=None),
            "mean_duration_ms": round(sum(durations) / len(durations), 2) if durations else None,
            "max_characters_per_second": round(max(speeds), 2) if speeds else None,
            "max_line_codepoints": max(line_lengths, default=None),
        },
    }
    return report, [(start, end) for _, _, start, end, _ in cues]


def compare(base, other):
    differences = [i for i, (a, b) in enumerate(zip(base, other), 1) if a != b]
    return {"exact": len(base) == len(other) and not differences,
            "count_match": len(base) == len(other),
            "mismatched_positions": differences}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source")
    parser.add_argument("--compare", action="append", default=[])
    parser.add_argument("--media-duration", type=float)
    parser.add_argument("--min-ms", type=int, default=800)
    parser.add_argument("--max-ms", type=int, default=7000)
    parser.add_argument("--max-cps", type=float, default=20)
    parser.add_argument("--max-line", type=int, default=42)
    args = parser.parse_args(argv)
    if (len(args.compare) > MAX_TRACKS - 1 or
            not 1 <= args.min_ms <= args.max_ms <= MAX_MS or
            not math.isfinite(args.max_cps) or not 1 <= args.max_cps <= 1000 or
            not 1 <= args.max_line <= MAX_LINE or
            (args.media_duration is not None and
             (not math.isfinite(args.media_duration) or
              not 0 < args.media_duration < MAX_MS / 1000))):
        print(json.dumps({"input_error": "invalid_limits"}))
        return 2
    settings = {"min_ms": args.min_ms, "max_ms": args.max_ms,
                "max_cps": args.max_cps, "max_line": args.max_line,
                "media_ms": round(args.media_duration * 1000)
                if args.media_duration is not None else None}
    try:
        source, times = audit(args.source, **settings)
        tracks = []
        for path in args.compare:
            result, other = audit(path, **settings)
            result["alignment"] = compare(times, other)
            tracks.append(result)
    except InputError as exc:
        print(json.dumps({"input_error": str(exc)}))
        return 2
    report = {"source": source, "comparisons": tracks, "thresholds": settings,
              "manual_review_required": True}
    report["structural_pass"] = not source["errors"] and all(
        not t["errors"] and t["alignment"]["exact"] for t in tracks)
    print(json.dumps(report, indent=2))
    return 0 if report["structural_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
