"""Review explicit scene-plan depth and action declarations without inspecting media."""
import json
import math
from itertools import combinations
import re
import sys

MAX_INPUT = 1_048_576
MAX_SHOTS = 400
ROLES = ("foreground", "midground", "background")
ACTIONS = ("independent", "camera_only", "static", "unknown")


def unique_keys(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def exact(obj, keys):
    if not isinstance(obj, dict) or set(obj) != keys:
        raise ValueError("unexpected or missing fields")


def token(value, nullable=False):
    if value is None and nullable:
        return None
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", value):
        raise ValueError("invalid opaque label")
    return value


def enum(value, options):
    if not isinstance(value, str) or value not in options:
        raise ValueError("invalid declaration")
    return value


def number(value, low, high):
    if value is None:
        return None
    if type(value) not in (int, float) or not low <= value <= high or not math.isfinite(value):
        raise ValueError("invalid numeric bound")
    return float(value)


def review_shot(shot):
    exact(shot, {"id", "layers", "overlaps"})
    ident = token(shot["id"])
    layers, overlaps = shot["layers"], shot["overlaps"]
    if not isinstance(layers, list) or len(layers) > 3 or not isinstance(overlaps, list) or len(overlaps) > 3:
        raise ValueError("invalid layer or overlap list")
    by_role = {}
    flags = []
    independent = []
    for row in layers:
        exact(row, {"role", "depth", "coverage_percent", "action", "action_id"})
        role = enum(row["role"], ROLES)
        if role in by_role:
            raise ValueError("duplicate layer role")
        depth = number(row["depth"], 0, 1)
        coverage = number(row["coverage_percent"], 0, 100)
        action = enum(row["action"], ACTIONS)
        action_id = token(row["action_id"], nullable=True)
        if action != "independent" and action_id is not None:
            raise ValueError("action ID only for independent actions")
        by_role[role] = {"depth": depth, "coverage_percent": coverage,
                         "action": action, "action_id": action_id}
        if depth is None:
            flags.append({"flag": "unknown_depth", "role": role})
        if coverage is None:
            flags.append({"flag": "unknown_coverage", "role": role})
        elif coverage == 0:
            flags.append({"flag": "zero_projected_coverage", "role": role})
        if action == "unknown":
            flags.append({"flag": "unknown_action", "role": role})
        elif action == "independent":
            if action_id is None:
                flags.append({"flag": "missing_independent_action_id", "role": role})
            elif coverage is not None and coverage > 0:
                independent.append(role)
            else:
                flags.append({"flag": "independent_action_coverage_unknown_or_zero", "role": role})
    missing = [r for r in ROLES if r not in by_role]
    for role in missing:
        flags.append({"flag": "missing_layer", "role": role})
    expected_pairs = [(a, b) for a, b in combinations(ROLES, 2) if a in by_role and b in by_role]
    for a, b in expected_pairs:
        x, y = (by_role[role]["depth"] for role in (a, b))
        if x is not None and y is not None and x >= y:
            flags.append({"flag": "depth_order_not_strict", "roles": [a, b]})
    seen_pairs = set()
    for row in overlaps:
        exact(row, {"layers", "overlap_percent", "front"})
        pair = row["layers"]
        if not isinstance(pair, list) or len(pair) != 2:
            raise ValueError("invalid overlap pair")
        a, b = [enum(role, ROLES) for role in pair]
        if a == b or a not in by_role or b not in by_role:
            raise ValueError("overlap references missing or same layer")
        a, b = sorted((a,b), key=ROLES.index)
        if (a,b) in seen_pairs:
            raise ValueError("duplicate overlap pair")
        seen_pairs.add((a,b))
        overlap = number(row["overlap_percent"], 0, 100)
        front = row["front"]
        if front is not None and front not in (a, b):
            raise ValueError("invalid overlap front role")
        pair_flags = []
        if overlap is None:
            pair_flags.append("unknown_overlap")
            if front is not None:
                pair_flags.append("front_claimed_for_unknown_overlap")
        elif overlap == 0:
            if front is not None:
                pair_flags.append("front_claimed_without_overlap")
        else:
            if front is None:
                pair_flags.append("unknown_front_layer")
            else:
                da, db = by_role[a]["depth"], by_role[b]["depth"]
                if da is None or db is None:
                    pair_flags.append("front_order_unverifiable")
                elif da == db or front != (a if da < db else b):
                    pair_flags.append("front_conflicts_with_depth")
            for role in (a,b):
                coverage = by_role[role]["coverage_percent"]
                if coverage is None:
                    pair_flags.append("overlap_coverage_unverifiable")
                    break
            if any(by_role[role]["coverage_percent"] is not None and
                   overlap > by_role[role]["coverage_percent"] for role in (a,b)):
                pair_flags.append("overlap_exceeds_layer_coverage")
        ca, cb = (by_role[role]["coverage_percent"] for role in (a,b))
        if overlap is not None and ca is not None and cb is not None and overlap + 1e-9 < max(0, ca + cb - 100):
            pair_flags.append("overlap_below_projected_area_minimum")
        flags.extend({"flag": f, "roles": [a,b]} for f in pair_flags)
    for a,b in expected_pairs:
        if (a,b) not in seen_pairs:
            flags.append({"flag": "missing_overlap_declaration", "roles": [a,b]})
    if not independent:
        flags.append({"flag": "no_positive_coverage_independent_action_declared"})
    return {"id": ident, "layers": by_role, "overlaps": overlaps, "flags": flags,
            "independent_action_roles": independent, "declared_plan_clear": not flags}


def evaluate(data):
    exact(data, {"shots"})
    shots = data["shots"]
    if not isinstance(shots, list) or not 1 <= len(shots) <= MAX_SHOTS:
        raise ValueError("invalid shot count")
    reports = []
    seen = set()
    for shot in shots:
        report = review_shot(shot)
        if report["id"] in seen:
            raise ValueError("duplicate shot ID")
        seen.add(report["id"])
        reports.append(report)
    flagged = sum(not r["declared_plan_clear"] for r in reports)
    return {"shot_count": len(reports), "flagged_shot_count": flagged,
            "shots": reports, "actual_media_reviewed": False,
            "movement_verified": False, "visual_quality_certified": False}


def parse(raw):
    if len(raw) > MAX_INPUT:
        raise ValueError("input exceeds limit")
    try:
        return evaluate(json.loads(raw, object_pairs_hook=unique_keys))
    except (RecursionError, OverflowError):
        raise ValueError("invalid input") from None


def main():
    try:
        result = parse(sys.stdin.buffer.read(MAX_INPUT + 1))
    except (ValueError, UnicodeError):
        print("Invalid scene plan; verify exact schema, bounds, roles and overlap pairs.", file=sys.stderr)
        return 2
    print(json.dumps(result, allow_nan=False, indent=2))
    return 3 if result["flagged_shot_count"] else 0


if __name__ == "__main__":
    sys.exit(main())
