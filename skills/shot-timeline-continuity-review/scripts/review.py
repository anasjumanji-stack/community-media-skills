"""Offline review of declared shot timeline structure."""
import argparse
import json
import os
from pathlib import Path
import re
import stat
import sys

MAX_BYTES = 256 * 1024
MAX_SHOTS = 1000
MAX_MS = 3 * 60 * 60 * 1000
ID = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,63}\Z")
KINDS = ("opening", "action", "hint", "reveal", "reflection", "cta")


class InputError(ValueError):
    pass


def read_local(path):
    path = Path(path)
    if path.suffix.lower() != ".json" or ".." in path.parts:
        raise InputError("invalid_path")
    if os.name != "posix" or not all(hasattr(os, key) for key in
                                     ("O_DIRECTORY", "O_NOFOLLOW", "O_NONBLOCK")):
        raise InputError("unsupported_platform")
    absolute = Path(os.path.abspath(path))
    current = os.open("/", os.O_RDONLY | os.O_DIRECTORY)
    try:
        for part in absolute.parts[1:-1]:
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                            dir_fd=current)
            os.close(current)
            current = child
        fd = os.open(absolute.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                     dir_fd=current)
        with os.fdopen(fd, "rb") as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise InputError("not_single_regular_file")
            if info.st_size > MAX_BYTES:
                raise InputError("file_too_large")
            data = stream.read(MAX_BYTES + 1)
    finally:
        os.close(current)
    if len(data) > MAX_BYTES:
        raise InputError("file_too_large")
    try:
        def unique(pairs):
            result = {}
            for key, value in pairs:
                if key in result:
                    raise InputError("duplicate_key")
                result[key] = value
            return result
        return json.loads(data.decode("utf-8"), object_pairs_hook=unique)
    except (ValueError, UnicodeError, RecursionError):
        raise InputError("invalid_json") from None


def valid_keys(value, required, optional=()):
    return isinstance(value, dict) and set(required) <= set(value) <= set(required) | set(optional)


def valid_ms(value, minimum=0):
    return type(value) is int and minimum <= value <= MAX_MS


def valid_id(value):
    return isinstance(value, str) and bool(ID.fullmatch(value))


def review(doc):
    required = {"version", "duration_ms", "require_two_hints", "cta", "shots"}
    if (not valid_keys(doc, required, {"guidance"}) or
            type(doc["version"]) is not int or doc["version"] != 1 or
            not valid_ms(doc["duration_ms"], 1) or
            type(doc["require_two_hints"]) is not bool or
            not isinstance(doc["shots"], list) or not 1 <= len(doc["shots"]) <= MAX_SHOTS):
        raise InputError("invalid_manifest")
    guidance = doc.get("guidance", {"min_ms": 3000, "max_ms": 5000})
    if (not valid_keys(guidance, {"min_ms", "max_ms"}) or
            not valid_ms(guidance["min_ms"], 1) or not valid_ms(guidance["max_ms"], 1) or
            guidance["max_ms"] < guidance["min_ms"]):
        raise InputError("invalid_guidance")
    cta = doc["cta"]
    if isinstance(cta, dict) and cta.get("policy") == "skip" and set(cta) == {"policy"}:
        hold = False
    elif (valid_keys(cta, {"policy", "min_hold_ms"}) and cta["policy"] == "hold" and
          valid_ms(cta["min_hold_ms"], 1)):
        hold = True
    else:
        raise InputError("invalid_cta_policy")
    issues, warnings = [], []
    shot_ids, event_ids, valid_hints = set(), set(), set()
    cta_shots = []
    duration = doc["duration_ms"]
    previous_start, previous_end = -1, 0
    maximum_end = 0
    valid_timeline = []
    for pos, shot in enumerate(doc["shots"], 1):
        def issue(code, **extra):
            issues.append(dict(code=code, position=pos, **extra))
        def warn(code):
            warnings.append({"code": code, "position": pos})
        if not valid_keys(shot, {"shot_id", "event_id", "kind", "start_ms", "end_ms"}):
            issue("invalid_shot")
            continue
        uid, event, kind = shot["shot_id"], shot["event_id"], shot["kind"]
        if not valid_id(uid):
            issue("invalid_shot_id")
        elif uid in shot_ids:
            issue("duplicate_shot_id")
        else:
            shot_ids.add(uid)
        if not valid_id(event):
            issue("invalid_event_id")
        elif event in event_ids:
            issue("duplicate_event_id")
        else:
            event_ids.add(event)
        if kind not in KINDS:
            issue("invalid_kind")
        start, end = shot["start_ms"], shot["end_ms"]
        if not valid_ms(start) or not valid_ms(end, 1) or end <= start:
            issue("invalid_interval")
            continue
        valid_timeline.append(pos)
        if start < previous_start:
            issue("nonmonotonic_start")
        if start > previous_end:
            issue("gap", milliseconds=start - previous_end)
        elif start < previous_end:
            issue("overlap", milliseconds=min(previous_end, end) - start)
        if end > duration:
            issue("past_declared_end")
        previous_start, previous_end = start, end
        maximum_end = max(maximum_end, end)
        length = end - start
        if kind == "cta":
            cta_shots.append((pos, length))
        elif not guidance["min_ms"] <= length <= guidance["max_ms"]:
            warn("outside_duration_guidance")
        if kind == "hint" and valid_id(event):
            valid_hints.add(event)
    if previous_end != duration:
        issues.append({"code": "final_end_mismatch"})
    if doc["require_two_hints"] and len(valid_hints) < 2:
        issues.append({"code": "insufficient_distinct_hint_events"})
    if not hold and cta_shots:
        issues.append({"code": "unexpected_cta"})
    elif hold:
        if len(cta_shots) != 1:
            issues.append({"code": "cta_count_mismatch"})
        else:
            pos, length = cta_shots[0]
            if pos != len(doc["shots"]):
                issues.append({"code": "cta_not_last", "position": pos})
            if length < cta["min_hold_ms"]:
                issues.append({"code": "cta_hold_too_short", "position": pos})
    return {
        "plan_consistent": not issues,
        "shot_count": len(doc["shots"]),
        "valid_interval_count": len(valid_timeline),
        "distinct_declared_hint_count": len(valid_hints),
        "declared_duration_ms": duration,
        "maximum_declared_end_ms": maximum_end,
        "issues": issues, "guidance_warnings": warnings,
        "rendered_action_verified": False, "edit_or_audio_verified": False,
        "manual_review_required": True,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("timeline")
    args = parser.parse_args(argv)
    try:
        result = review(read_local(args.timeline))
    except (InputError, OSError, OverflowError):
        print(json.dumps({"input_error": "invalid_or_unreadable_timeline"}))
        return 2
    print(json.dumps(result, indent=2))
    return 0 if result["plan_consistent"] else 1


if __name__ == "__main__":
    sys.exit(main())
