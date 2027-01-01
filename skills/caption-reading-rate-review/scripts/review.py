"""Validate numeric caption design metrics; no subtitle text or media access."""
import json
import math
import re
import sys

MAX_INPUT = 1_048_576
MAX_CUES = 2000
MAX_LENGTH = 24 * 60 * 60 * 1000


def unique_keys(entries):
    result = {}
    for key, value in entries:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result


def exact(obj, fields):
    if not isinstance(obj, dict) or set(obj) != fields:
        raise ValueError("Missing or extra field")


def integer(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError("Integer outside bounds")
    return value


def language_tag(value):
    if not isinstance(value, str) or not re.fullmatch(
        r"[a-z]{2,3}(?:-[A-Za-z0-9]{2,8}){0,3}", value
    ):
        raise ValueError("Language label must be a concise tag")
    return value


def thresholds(value, duration):
    exact(value, {"count_unit", "max_per_second", "min_exposure_ms", "min_gap_ms"})
    unit = value["count_unit"]
    if unit not in ("word", "glyph"):
        raise ValueError("Count unit must be word or glyph")
    rate = value["max_per_second"]
    if type(rate) not in (int, float) or not 0 < rate <= 1000 or not math.isfinite(rate):
        raise ValueError("Invalid reading rate")
    return {
        "count_unit": unit, "max_per_second": rate,
        "min_exposure_ms": integer(value["min_exposure_ms"], 1, MAX_LENGTH),
        "min_gap_ms": integer(value["min_gap_ms"], 0, MAX_LENGTH)
    }


def evaluate(data):
    exact(data, {"duration_ms", "languages", "cues"})
    duration = integer(data["duration_ms"], 1, MAX_LENGTH)
    raw_limits = data["languages"]
    if not isinstance(raw_limits, dict) or not 1 <= len(raw_limits) <= 32:
        raise ValueError("Require 1–32 explicit language profiles")
    limits = {}
    for tag, profile in raw_limits.items():
        language_tag(tag)
        key = tag.casefold()
        if key in limits:
            raise ValueError("Duplicate equivalent language labels")
        limits[key] = thresholds(profile, duration)
    cues = data["cues"]
    if not isinstance(cues, list) or not 1 <= len(cues) <= MAX_CUES:
        raise ValueError("Require 1–2000 cues")

    seen_ids = set()
    max_end = {}
    prior_start = -1
    reviewed = []
    summary = {}
    for cue in cues:
        exact(cue, {"id", "language", "start_ms", "end_ms", "count"})
        ident = cue["id"]
        if not isinstance(ident, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", ident):
            raise ValueError("Invalid opaque cue ID")
        if ident in seen_ids:
            raise ValueError("Duplicate cue ID")
        seen_ids.add(ident)
        lang = language_tag(cue["language"]).casefold()
        if lang not in limits:
            raise ValueError("Missing language thresholds")
        profile = limits[lang]
        start = integer(cue["start_ms"], 0, duration)
        end = integer(cue["end_ms"], 1, duration)
        count = integer(cue["count"], 1, 10000)
        if end <= start or start < prior_start:
            raise ValueError("Cue ordering or interval invalid")
        prior_start = start
        exposure = end - start
        rate = 1000 * count / exposure
        structural_flags = []
        design_flags = []
        if rate > profile["max_per_second"]:
            design_flags.append("above_rate_limit")
        if exposure < profile["min_exposure_ms"]:
            design_flags.append("short_exposure")
        previous = max_end.get(lang)
        # Use farthest prior end so a nested cue cannot hide a collision.
        gap = None if previous is None else start - previous[0]
        if gap is not None:
            if gap < 0:
                structural_flags.append("same_language_collision")
            elif gap < profile["min_gap_ms"]:
                design_flags.append("short_gap")
        if previous is None or end > previous[0]:
            max_end[lang] = (end, ident)
        summary.setdefault(lang, {"cues": 0, "structural_flagged": 0, "design_flagged": 0})
        group = summary[lang]
        group["cues"] += 1
        group["structural_flagged"] += bool(structural_flags)
        group["design_flagged"] += bool(design_flags)
        reviewed.append({
            "id": ident, "language": cue["language"], "start_ms": start, "end_ms": end,
            "count": count, "count_unit": profile["count_unit"], "exposure_ms": exposure,
            "count_per_second": rate, "gap_from_farthest_prior_end_ms": gap,
            "prior_reference_id": previous[1] if previous else None,
            "structural_flags": structural_flags, "readability_proxy_flags": design_flags,
        })
    structural = sum(bool(c["structural_flags"]) for c in reviewed)
    design = sum(bool(c["readability_proxy_flags"]) for c in reviewed)
    return {
        "cue_count": len(reviewed),
        "structural_flagged_cues": structural,
        "readability_proxy_flagged_cues": design,
        "by_language": summary,
        "cues": reviewed,
        "text_accuracy_verified": False,
        "render_readability_verified": False,
        "visual_review_required": True,
    }


def parse(raw):
    if len(raw) > MAX_INPUT:
        raise ValueError("Input exceeds limit")
    try:
        return evaluate(json.loads(raw, object_pairs_hook=unique_keys))
    except (RecursionError, OverflowError):
        raise ValueError("Invalid input") from None


def main():
    try:
        result = parse(sys.stdin.buffer.read(MAX_INPUT + 1))
    except (ValueError, UnicodeError):
        print("Invalid caption metrics; verify exact schema, order, bounds and language thresholds.", file=sys.stderr)
        return 2
    print(json.dumps(result, allow_nan=False, indent=2))
    return 3 if result["structural_flagged_cues"] or result["readability_proxy_flagged_cues"] else 0


if __name__ == "__main__":
    sys.exit(main())
