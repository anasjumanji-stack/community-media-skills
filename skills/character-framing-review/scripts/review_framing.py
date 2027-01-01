#!/usr/bin/env python3
"""Bounded deterministic check of declared framing metadata; no media access."""
import json
import math
import re
import sys

MAX_INPUT = 256 * 1024
MAX_SHOTS = 200
MAX_SUBJECTS = 32

def require(condition, label):
    if not condition:
        raise ValueError(label)

def number(value, label, lo, hi):
    require(type(value) in (int, float), f"{label}: expected number")
    require(math.isfinite(value) and lo <= value <= hi, f"{label}: out of range")
    return float(value)

def integer(value, label, lo, hi):
    require(type(value) is int and lo <= value <= hi, f"{label}: expected integer {lo}..{hi}")
    return value

def record(value, label, required, optional=()):
    require(type(value) is dict, f"{label}: expected object")
    require(set(required) <= value.keys(), f"{label}: missing field")
    require(value.keys() <= set(required) | set(optional), f"{label}: unknown field")
    return value

def identifier(value, label, seen):
    require(type(value) is str and re.fullmatch(r"[A-Za-z0-9_-]{1,80}", value) is not None,
            f"{label}: invalid id")
    require(value not in seen, f"{label}: duplicate id")
    seen.add(value)
    return value

def review(data):
    root = record(data, "root", ("canvas", "shots"), ("safe_margin", "occlusion_threshold"))
    canvas = record(root["canvas"], "canvas", ("width", "height"))
    width = integer(canvas["width"], "width", 1, 16384)
    height = integer(canvas["height"], "height", 1, 16384)
    margin = integer(root.get("safe_margin", 0), "safe_margin", 0, (min(width, height)-1)//2)
    threshold = number(root.get("occlusion_threshold", .25), "occlusion_threshold", 0.000001, 1)
    shots = root["shots"]
    require(type(shots) is list and 1 <= len(shots) <= MAX_SHOTS, "shots: expected 1..200 records")
    output = []
    shot_ids = set()
    for shot in shots:
        shot = record(shot, "shot", ("id", "subjects"))
        sid = identifier(shot["id"], "shot.id", shot_ids)
        subjects = shot["subjects"]
        require(type(subjects) is list and 1 <= len(subjects) <= MAX_SUBJECTS,
                "subjects: expected 1..32 records")
        subject_ids = set()
        for subject in subjects:
            subject = record(subject, "subject", ("id", "bbox", "action_occlusion"), ("intent",))
            uid = identifier(subject["id"], "subject.id", subject_ids)
            intent = subject.get("intent", "full-body")
            require(intent in ("full-body", "close-up"), "intent: expected full-body or close-up")
            box = subject["bbox"]
            require(type(box) is list and len(box) == 4, "bbox: four coordinates required")
            l,t,r,b = [number(x, "bbox coordinate", -1_000_000, 1_000_000) for x in box]
            require(l < r and t < b, "bbox: positive width and height required")
            overlap = max(0, min(r, width) - max(l, 0)) * max(0, min(b, height) - max(t, 0))
            area = (r-l)*(b-t)
            require(area >= 1e-9, "bbox: rectangle area too small")
            frac = min(1, overlap / area)
            occlusion = subject["action_occlusion"]
            if occlusion is not None:
                occlusion = number(occlusion, "action_occlusion", 0, 1)
            flags = []
            if overlap == 0:
                flags.append("outside_canvas")
            if intent == "full-body" and (l < 0 or t < 0 or r > width or b > height):
                flags.append("cropped_full_body")
            elif intent == "full-body" and (l < margin or t < margin or r > width-margin or b > height-margin):
                flags.append("safe_margin_risk")
            if occlusion is None:
                flags.append("action_occlusion_unknown")
            elif occlusion >= threshold:
                flags.append("obstructed_action")
            output.append({"shot_id": sid, "subject_id": uid, "intent": intent,
                           "visible_rectangle_fraction": round(frac, 6),
                           "declared_action_occlusion": occlusion, "flags": flags})
    return {"basis": "declared_pre_render_metadata_only",
            "threshold": threshold, "safe_margin": margin,
            "flagged_subject_count": sum(bool(x["flags"]) for x in output),
            "subjects": output}

def strict_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("duplicate key")
        obj[key] = value
    return obj

def reject_constant(_):
    raise ValueError("nonfinite JSON constant")

def finite_float(token):
    value = float(token)
    if not math.isfinite(value):
        raise ValueError("nonfinite JSON number")
    return value

def main():
    try:
        raw = sys.stdin.buffer.read(MAX_INPUT + 1)
        require(len(raw) <= MAX_INPUT, "input exceeds 256 KiB")
        result = review(json.loads(raw, object_pairs_hook=strict_object,
                                   parse_constant=reject_constant, parse_float=finite_float))
    except (ValueError, TypeError, OverflowError, RecursionError):
        print('{"error":"invalid framing metadata"}', file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=True, allow_nan=False, indent=2))
    return 1 if result["flagged_subject_count"] else 0

if __name__ == "__main__":
    raise SystemExit(main())
