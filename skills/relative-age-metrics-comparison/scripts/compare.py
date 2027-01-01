"""Bounded, offline matched-pair analytics. No account or filesystem access."""
import json
import math
import re
import statistics
import sys

MAX_INPUT = 1_048_576
MAX_PAIRS = 200
MAX_AGE = 10 * 366 * 86400
MAX_COUNT = 10**12
METRICS = ("shares_per_100_views", "watch_seconds", "skip_percent")
ROW_FIELDS = {"id", "age_seconds", "views", "shares", "watch_seconds", "skip_percent"}


def unique_keys(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def exact_keys(value, keys):
    if not isinstance(value, dict) or set(value) != keys:
        raise ValueError("unexpected or missing fields")


def bounded_integer(value, max_value, nullable=False):
    if nullable and value is None:
        return None
    if type(value) is not int or not 0 <= value <= max_value:
        raise ValueError("integer out of bounds or wrong type")
    return value


def bounded_float(value, max_value):
    if value is None:
        return None
    if type(value) not in (int, float) or not 0 <= value <= max_value or not math.isfinite(value):
        raise ValueError("numeric metric out of bounds or wrong type")
    return float(value)


def parse_row(row, seen):
    exact_keys(row, ROW_FIELDS)
    ident = row["id"]
    if not isinstance(ident, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", ident):
        raise ValueError("invalid pseudonymous post ID")
    if ident in seen:
        raise ValueError("duplicate post ID")
    seen.add(ident)
    age = bounded_integer(row["age_seconds"], MAX_AGE)
    views = bounded_integer(row["views"], MAX_COUNT, nullable=True)
    shares = bounded_integer(row["shares"], MAX_COUNT, nullable=True)
    watch = bounded_float(row["watch_seconds"], 86400)
    skip = bounded_float(row["skip_percent"], 100)
    rate = 100 * shares / views if views and shares is not None else None
    return {"id": ident, "age_seconds": age, "views": views, "shares": shares,
            "shares_per_100_views": rate, "watch_seconds": watch, "skip_percent": skip}


def evaluate(doc):
    exact_keys(doc, {"age_tolerance_seconds", "pairs"})
    tolerance = bounded_integer(doc["age_tolerance_seconds"], MAX_AGE)
    pairs = doc["pairs"]
    if not isinstance(pairs, list) or not 1 <= len(pairs) <= MAX_PAIRS:
        raise ValueError("pairs must contain 1–200 entries")
    seen = set()
    matched = []
    excluded = []
    deltas = {name: [] for name in METRICS}
    for pair in pairs:
        exact_keys(pair, {"baseline", "candidate"})
        baseline = parse_row(pair["baseline"], seen)
        candidate = parse_row(pair["candidate"], seen)
        age_gap = abs(candidate["age_seconds"] - baseline["age_seconds"])
        item = {"baseline": baseline, "candidate": candidate, "age_gap_seconds": age_gap}
        if age_gap > tolerance:
            item.update({"reason": "age_gap_exceeds_tolerance"})
            excluded.append(item)
            continue
        item["delta_candidate_minus_baseline"] = {}
        for name in METRICS:
            a, b = baseline[name], candidate[name]
            delta = None if a is None or b is None else b - a
            item["delta_candidate_minus_baseline"][name] = delta
            if delta is not None:
                deltas[name].append(delta)
        matched.append(item)
    return {"age_tolerance_seconds": tolerance,
            "matched_pair_count": len(matched), "excluded_pair_count": len(excluded),
            "pairs": matched, "excluded": excluded,
            "paired_equal_weight_deltas": {
                name: {"available_pairs": len(values), "missing_pairs": len(matched) - len(values),
                       "mean_delta": statistics.fmean(values) if values else None}
                for name, values in deltas.items()},
            "interpretation": "Descriptive only; metric definitions and match design require source review."}


def parse(raw):
    if len(raw) > MAX_INPUT:
        raise ValueError("input exceeds 1 MiB")
    try:
        return evaluate(json.loads(raw, object_pairs_hook=unique_keys,
                               parse_constant=lambda _: (_ for _ in ()).throw(ValueError("non-finite JSON"))))
    except RecursionError:
        raise ValueError("JSON nesting too deep") from None


def main():
    try:
        result = parse(sys.stdin.buffer.read(MAX_INPUT + 1))
    except (ValueError, UnicodeError):
        print("Invalid input; check documented schema, unique IDs, limits and finite values.", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=True, allow_nan=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
