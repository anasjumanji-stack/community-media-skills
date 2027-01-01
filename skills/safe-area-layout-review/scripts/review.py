#!/usr/bin/env python3
"""Review explicitly supplied axis-aligned overlay geometry, not actual pixels."""
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
import json
import re
import sys

MAX_BYTES = 256 * 1024
MAX_SIDE = 16_384
MAX_SHOTS = 120
MAX_PER_SHOT = 24
MAX_TOTAL = 600
MAX_REGIONS = 32
ID_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}\Z")
RECT_KEYS = {"x", "y", "width", "height"}


class InvalidLayout(Exception):
    def __init__(self, reason, path):
        self.reason = reason
        self.path = path
        super().__init__(reason)


def invalid(reason, path):
    raise InvalidLayout(reason, path)


def fields(obj, keys, path):
    if type(obj) is not dict or set(obj) != keys:
        invalid("unexpected_or_missing_fields", path)
    return obj


def array(obj, minimum, maximum, path):
    if type(obj) is not list or not minimum <= len(obj) <= maximum:
        invalid("invalid_array_length", path)
    return obj


def ident(obj, path):
    if type(obj) is not str or not ID_RE.fullmatch(obj):
        invalid("invalid_identifier", path)
    return obj


def num(value, limit, path, positive=False):
    if type(value) not in (int, Decimal):
        invalid("coordinate_not_a_number", path)
    d = Decimal(value)
    # Bounded precision is important for deterministic comparisons. No NaN,
    # infinity, giant exponents or silent rounding to a boundary.
    if not d.is_finite() or abs(d) > limit:
        invalid("coordinate_out_of_bounds", path)
    exp = d.as_tuple().exponent
    if abs(exp) > 6:
        invalid("coordinate_precision_exceeded", path)
    if positive and d <= 0:
        invalid("nonpositive_dimension", path)
    return d


def integer(value, lo, hi, path):
    if type(value) is not int or not lo <= value <= hi:
        invalid("invalid_canvas_dimension", path)
    return value


@dataclass(frozen=True)
class Box:
    x: Decimal
    y: Decimal
    width: Decimal
    height: Decimal

    @property
    def right(self):
        return self.x + self.width

    @property
    def bottom(self):
        return self.y + self.height

    @property
    def area(self):
        return self.width * self.height

    def json(self):
        return {name: outnum(getattr(self, name)) for name in ("x", "y", "width", "height")}


def outnum(d):
    # Calculations are exact Decimal; finite bounded display values use JSON numbers.
    return int(d) if d == d.to_integral_value() else float(d)


def rectangle(obj, canvas, path):
    fields(obj, RECT_KEYS, path)
    # Overlays may be partly or wholly outside canvas so crop can be detected,
    # but cap coordinates to four canvas spans in either direction.
    return Box(num(obj["x"], canvas.width * 4, path + ".x"),
               num(obj["y"], canvas.height * 4, path + ".y"),
               num(obj["width"], canvas.width * 4, path + ".width", positive=True),
               num(obj["height"], canvas.height * 4, path + ".height", positive=True))


def intersection(a, b):
    x, y = max(a.x, b.x), max(a.y, b.y)
    right, bottom = min(a.right, b.right), min(a.bottom, b.bottom)
    if right <= x or bottom <= y:
        return None
    return Box(x, y, right - x, bottom - y)


def breach(rect, region):
    """Distances that exceed each boundary, even if rectangle lies wholly beyond it."""
    zero = Decimal(0)
    offsets = {"left": max(zero, region.x - rect.x),
               "top": max(zero, region.y - rect.y),
               "right": max(zero, rect.right - region.right),
               "bottom": max(zero, rect.bottom - region.bottom)}
    return {k: outnum(v) for k, v in offsets.items() if v > 0}


def review(obj):
    fields(obj, {"schema_version", "canvas", "units", "safe_regions", "shots"}, "$")
    if type(obj["schema_version"]) is not int or obj["schema_version"] != 1:
        invalid("unsupported_schema_version", "$.schema_version")
    dims = fields(obj["canvas"], {"width_px", "height_px"}, "$.canvas")
    w = integer(dims["width_px"], 1, MAX_SIDE, "$.canvas.width_px")
    h = integer(dims["height_px"], 1, MAX_SIDE, "$.canvas.height_px")
    units = obj["units"]
    if type(units) is not str or units not in ("px", "normalized"):
        invalid("unsupported_units", "$.units")
    cw, ch = (Decimal(w), Decimal(h)) if units == "px" else (Decimal(1), Decimal(1))
    canvas = Box(Decimal(0), Decimal(0), cw, ch)

    raw = obj["safe_regions"]
    if type(raw) is not dict or not 1 <= len(raw) <= MAX_REGIONS:
        invalid("invalid_safe_region_count", "$.safe_regions")
    regions = {}
    for i, (key, value) in enumerate(raw.items()):
        path = f"$.safe_regions[{i}]"
        key = ident(key, path)
        box = rectangle(value, canvas, path)
        if breach(box, canvas):
            invalid("safe_region_outside_canvas", path)
        regions[key] = box

    shots = array(obj["shots"], 1, MAX_SHOTS, "$.shots")
    seen = set()
    total = 0
    result = []
    summary = {"shots": len(shots), "overlays": 0, "canvas_crop": 0,
               "safe_region_breach": 0, "overlap_pairs": 0, "visible_overlap_pairs": 0}
    for i, shot in enumerate(shots):
        path = f"$.shots[{i}]"
        fields(shot, {"id", "safe_region_id", "overlays"}, path)
        sid = ident(shot["id"], path + ".id")
        if sid in seen:
            invalid("duplicate_shot_id", path + ".id")
        seen.add(sid)
        region_id = ident(shot["safe_region_id"], path + ".safe_region_id")
        if region_id not in regions:
            invalid("unknown_safe_region", path + ".safe_region_id")
        region = regions[region_id]
        raw_overlays = array(shot["overlays"], 0, MAX_PER_SHOT, path + ".overlays")
        total += len(raw_overlays)
        if total > MAX_TOTAL:
            invalid("too_many_total_overlays", path + ".overlays")
        ov_seen, overlays, details = set(), [], []
        for j, raw_ov in enumerate(raw_overlays):
            op = f"{path}.overlays[{j}]"
            fields(raw_ov, {"id", "box"}, op)
            oid = ident(raw_ov["id"], op + ".id")
            if oid in ov_seen:
                invalid("duplicate_overlay_id_in_shot", op + ".id")
            ov_seen.add(oid)
            box = rectangle(raw_ov["box"], canvas, op + ".box")
            crop = breach(box, canvas)
            safe = breach(box, region)
            clipped = intersection(box, canvas)
            summary["overlays"] += 1
            summary["canvas_crop"] += bool(crop)
            summary["safe_region_breach"] += bool(safe)
            overlays.append((oid, box))
            details.append({"id": oid, "box": box.json(),
                            "canvas_crop": crop, "safe_region_breach": safe,
                            "visible_box": clipped.json() if clipped else None})
        overlaps = []
        for j, (aid, a) in enumerate(overlays):
            for bid, b in overlays[j + 1:]:
                cross = intersection(a, b)
                if cross is None:
                    continue
                visible = intersection(cross, canvas)
                summary["overlap_pairs"] += 1
                summary["visible_overlap_pairs"] += bool(visible)
                overlaps.append({"a": aid, "b": bid, "intersection": cross.json(),
                                 "area": outnum(cross.area),
                                 "visible_area": outnum(visible.area) if visible else 0})
        result.append({"id": sid, "safe_region_id": region_id,
                       "safe_region": region.json(), "overlays": details, "overlaps": overlaps})

    needs_review = bool(summary["canvas_crop"] or summary["safe_region_breach"]
                        or summary["overlap_pairs"])
    report = {"status": "review" if needs_review else "pass",
              "units": units, "area_units": "px^2" if units == "px" else "fraction_of_canvas_area",
              "canvas": {"width_px": w, "height_px": h},
              "summary": summary, "shots": result}
    return 1 if needs_review else 0, report


def reject_constant(_):
    invalid("nonfinite_json_number", "$")


def unique_pairs(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            invalid("duplicate_json_key", "$")
        out[key] = value
    return out


def parse_and_review(data):
    if not 1 <= len(data) <= MAX_BYTES:
        return 2, {"status": "invalid", "reason": "input_size_out_of_bounds", "path": "$"}
    try:
        obj = json.loads(data.decode("utf-8", errors="strict"), parse_float=Decimal,
                         parse_constant=reject_constant, object_pairs_hook=unique_pairs)
        return review(obj)
    except InvalidLayout as e:
        return 2, {"status": "invalid", "reason": e.reason, "path": e.path}
    except (UnicodeError, ValueError, TypeError, InvalidOperation, RecursionError, OverflowError):
        return 2, {"status": "invalid", "reason": "invalid_json_or_numeric_input", "path": "$"}


def main():
    data = sys.stdin.buffer.read(MAX_BYTES + 1)
    code, report = parse_and_review(data)
    print(json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True, allow_nan=False))
    return code


if __name__ == "__main__":
    sys.exit(main())
