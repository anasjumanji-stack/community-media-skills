#!/usr/bin/env python3
"""Bounded stdin-only contrast ratio review of explicitly declared opaque sRGB colors."""
import argparse
import json
import math
import re
import sys

MAX_BYTES = 1024 * 1024
MAX_OVERLAYS = 1000
IDENTIFIER = re.compile(r"[A-Za-z0-9_-]{1,64}", re.ASCII)


class Invalid(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise Invalid(message)


def exact_keys(value, keys, location):
    require(type(value) is dict and set(value) == set(keys),
            f"{location}: unexpected or missing fields")


def duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON object key")
        result[key] = value
    return result


def reject_constant(_value):
    raise Invalid("non-finite JSON constant")


def load(source):
    raw = source.read(MAX_BYTES + 1)
    require(len(raw) <= MAX_BYTES, "manifest exceeds byte limit")
    return json.loads(raw.decode("utf-8"), object_pairs_hook=duplicate_keys,
                      parse_constant=reject_constant)


def color(value, location):
    require(type(value) is dict, f"{location}: expected color object")
    state = value.get("state")
    require(type(state) is str and state in ("opaque", "unknown", "transparent"),
            f"{location}: invalid color state")
    if state != "opaque":
        exact_keys(value, ("state",), location)
        return state, None
    exact_keys(value, ("state", "rgb"), location)
    rgb = value["rgb"]
    require(type(rgb) is list and len(rgb) == 3 and
            all(type(c) is int and 0 <= c <= 255 for c in rgb),
            f"{location}: expected three integer sRGB channels in 0..255")
    return state, rgb


def linear_channel(value):
    value = value / 255
    return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4


def luminance(rgb):
    r, g, b = map(linear_channel, rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    la, lb = luminance(a), luminance(b)
    lighter, darker = max(la, lb), min(la, lb)
    return (lighter + 0.05) / (darker + 0.05)


def review(document):
    exact_keys(document, ("version", "overlays"), "manifest")
    require(type(document["version"]) is int and document["version"] == 1,
            "manifest: expected version 1")
    overlays = document["overlays"]
    require(type(overlays) is list and 1 <= len(overlays) <= MAX_OVERLAYS,
            "overlays: expected nonempty bounded array")
    seen = set()
    results = []
    counts = {"meets_threshold": 0, "below_threshold": 0, "held": 0}
    for i, item in enumerate(overlays):
        loc = f"overlays[{i}]"
        exact_keys(item, ("id", "foreground", "background", "minimum_ratio"), loc)
        label = item["id"]
        require(type(label) is str and IDENTIFIER.fullmatch(label) is not None,
                f"{loc}: invalid opaque overlay id")
        require(label not in seen, f"{loc}: duplicate overlay id")
        seen.add(label)
        minimum = item["minimum_ratio"]
        require(type(minimum) in (int, float) and 1 <= minimum <= 21 and
                math.isfinite(minimum), f"{loc}: minimum_ratio must be finite and in 1..21")
        fg_state, fg = color(item["foreground"], f"{loc}.foreground")
        bg_state, bg = color(item["background"], f"{loc}.background")
        reasons = []
        if fg_state != "opaque":
            reasons.append(f"foreground_{fg_state}")
        if bg_state != "opaque":
            reasons.append(f"background_{bg_state}")
        row = {"id": label, "minimum_ratio": minimum,
               "foreground_state": fg_state, "background_state": bg_state}
        if reasons:
            row.update(status="held", ratio=None, reasons=reasons)
        else:
            actual = contrast(fg, bg)
            # Preserve the full Python floating result; do not round for threshold checks.
            row.update(status="meets_threshold" if actual >= minimum else "below_threshold",
                       ratio=actual, reasons=[])
        counts[row["status"]] += 1
        results.append(row)
    return {
        "status": "review_needed" if counts["below_threshold"] or counts["held"]
                  else "all_declared_pairs_meet_threshold",
        "counts": counts, "results": results,
        "scope": "Declared opaque sRGB pairs only; user-supplied thresholds; "
                 "no footage, compositing, actual legibility, accessibility conformance, "
                 "or visual quality verification."
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args(argv)
    try:
        report = review(load(sys.stdin.buffer))
    except (Invalid, OSError, UnicodeError, ValueError, RecursionError, OverflowError) as exc:
        message = str(exc) if isinstance(exc, Invalid) else "unreadable or malformed JSON"
        print(json.dumps({"status": "invalid_manifest", "error": message}))
        return 2
    print(json.dumps(report, indent=2, sort_keys=True, allow_nan=False))
    return 1 if report["status"] == "review_needed" else 0


if __name__ == "__main__":
    sys.exit(main())
