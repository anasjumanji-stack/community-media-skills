import itertools
import json
import math
import sys

MAX_BYTES = 262144


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate key")
        result[key] = value
    return result


def number(value, low, high):
    if type(value) not in (int, float) or not math.isfinite(value) or not low <= value <= high:
        raise ValueError("number")
    return float(value)


def integer(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError("integer")
    return value


def point(value, width, height):
    if type(value) is not list or len(value) != 2:
        raise ValueError("point")
    return complex(number(value[0], 0, width - 1), number(value[1], 0, height - 1))


def spread(points):
    diameter2 = max(abs(a - b)**2 for a, b in itertools.combinations(points, 2))
    if diameter2 < 16 or len(set(points)) != len(points):
        return False
    area2 = max(abs(((b - a).conjugate() * (c - a)).imag)
                for a, b, c in itertools.combinations(points, 3))
    return area2 / diameter2 >= 0.02


def fit(base, current):
    p, q = sum(base) / len(base), sum(current) / len(current)
    denominator = sum(abs(v - p)**2 for v in base)
    m = sum((b - q) * (a - p).conjugate() for a, b in zip(base, current)) / denominator
    t = q - m * p
    return m, t, max(abs(m * a + t - b) for a, b in zip(base, current))


def unknown(index, reason):
    return {"status": "UNKNOWN", "frame_index": index, "reason": reason,
            "visual_approval": False}


def review(raw):
    if not 0 < len(raw) <= MAX_BYTES:
        raise ValueError("size")
    d = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
    if type(d) is not dict or set(d) != {"width", "height", "tolerance_px", "threshold_px", "frames"}:
        raise ValueError("fields")
    w, h = integer(d["width"], 2, 8192), integer(d["height"], 2, 8192)
    tol, threshold = number(d["tolerance_px"], .001, 20), number(d["threshold_px"], .001, 8192)
    rows = d["frames"]
    if type(rows) is not list or not 2 <= len(rows) <= 120:
        raise ValueError("frame count")
    obs = []
    old_i = old_t = -1
    for row in rows:
        if type(row) is not dict or set(row) != {"index", "time_ms", "subject", "anchors"}:
            raise ValueError("frame fields")
        i, t = integer(row["index"], 0, 10**8), integer(row["time_ms"], 0, 10**9)
        if i <= old_i or t <= old_t:
            raise ValueError("frame order")
        old_i, old_t = i, t
        s = None if row["subject"] is None else point(row["subject"], w, h)
        a = row["anchors"]
        if a is not None:
            if type(a) is not dict or len(a) > 16 or any(not k or len(k) > 64 for k in a):
                raise ValueError("anchors")
            a = {k: point(v, w, h) for k, v in a.items()}
        obs.append((i, t, s, a))
    first, _, s0, a0 = obs[0]
    if s0 is None or a0 is None or len(a0) < 3:
        return unknown(first, "missing_subject_or_anchors")
    ids = sorted(a0)
    base = [a0[k] for k in ids]
    if not spread(base):
        return unknown(first, "poorly_conditioned_anchors")
    out = []
    for i, t, s, a in obs:
        if s is None or a is None or len(a) < 3:
            return unknown(i, "missing_subject_or_anchors")
        if set(a) != set(ids):
            return unknown(i, "anchor_ids_mismatch")
        current = [a[k] for k in ids]
        if not spread(current):
            return unknown(i, "poorly_conditioned_anchors")
        m, b, res = fit(base, current)
        if not .25 <= abs(m) <= 4 or res > tol:
            return unknown(i, "fit_residual_or_scale_outside_bounds")
        displacement = (s - b) / m - s0
        out.append({"index": i, "time_ms": t, "scale": abs(m),
                    "rotation_degrees": math.degrees(math.atan2(m.imag, m.real)),
                    "translation_px": [b.real, b.imag], "max_anchor_residual_px": res,
                    "baseline_displacement_px": [displacement.real, displacement.imag],
                    "displacement_px": abs(displacement)})
    maximum = max(v["displacement_px"] for v in out)
    return {"status": ("RELATIVE_DISPLACEMENT_AT_OR_ABOVE_THRESHOLD"
                       if maximum >= threshold else "RELATIVE_DISPLACEMENT_BELOW_THRESHOLD"),
            "max_displacement_px": maximum, "threshold_px": threshold, "frames": out,
            "visual_approval": False}


def main():
    try:
        result = review(sys.stdin.buffer.read(MAX_BYTES + 1))
    except (ValueError, TypeError, OverflowError, UnicodeError, RecursionError):
        print('{"status":"INVALID_INPUT","visual_approval":false}')
        return 2
    print(json.dumps(result))
    return 1 if result["status"] == "UNKNOWN" else 0


if __name__ == "__main__":
    sys.exit(main())
