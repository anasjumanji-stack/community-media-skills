import json
import re
import sys

MAX_BYTES = 131072
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", re.ASCII)


def ident(s):
    if type(s) is not str or not ID.fullmatch(s):
        raise ValueError("invalid ID")
    return s


def nullable_id(s):
    return None if s is None else ident(s)


def nullable_int(v):
    if v is not None and (type(v) is not int or not 0 <= v <= 10**9):
        raise ValueError("invalid integer")
    return v


def unique(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise ValueError("duplicate JSON key")
        out[k] = v
    return out


def review(raw):
    if not 0 < len(raw) <= MAX_BYTES:
        raise ValueError("size")
    d = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
    if type(d) is not dict or set(d) != {"object_id", "checkpoints", "observations"}:
        raise ValueError("fields")
    target, plan, rows = ident(d["object_id"]), d["checkpoints"], d["observations"]
    if type(plan) is not list or not 2 <= len(plan) <= 100 or type(rows) is not list or len(rows) > 100:
        raise ValueError("counts")
    expected, prior = {}, None
    for p in plan:
        if type(p) is not dict or set(p) != {"id", "state_id"}:
            raise ValueError("checkpoint fields")
        i, s = ident(p["id"]), ident(p["state_id"])
        if i in expected or s == prior:
            raise ValueError("duplicate checkpoint or unchanged adjacent plan")
        expected[i], prior = s, s
    evidence = {}
    for r in rows:
        if type(r) is not dict or set(r) != {"checkpoint_id", "object_id", "state_id", "frame", "time_ms", "confidence"}:
            raise ValueError("observation fields")
        i, o, s = ident(r["checkpoint_id"]), nullable_id(r["object_id"]), nullable_id(r["state_id"])
        f, t, c = nullable_int(r["frame"]), nullable_int(r["time_ms"]), r["confidence"]
        if i not in expected or i in evidence or c not in ("confirmed", "uncertain", "unavailable"):
            raise ValueError("unexpected/duplicate observation or confidence")
        if c == "unavailable" and any(v is not None for v in (o, s, f, t)):
            raise ValueError("unavailable must be null")
        if (f is None) != (t is None):
            raise ValueError("partial timestamp")
        evidence[i] = (o, s, f, t, c)
    last_f = last_t = -1
    previous_confirmed = None
    results = []
    for i, wanted in expected.items():
        e = evidence.get(i)
        if e is not None:
            o, s, f, t, c = e
            if f is not None:
                if f <= last_f or t <= last_t:
                    raise ValueError("non-increasing frame/time")
                last_f, last_t = f, t
        if e is None or c != "confirmed" or o != target or s is None or f is None:
            status, repeated, previous_confirmed = "UNKNOWN", False, None
        else:
            status = "MATCHED" if s == wanted else "MISMATCH"
            repeated = previous_confirmed == s
            if repeated:
                status = "REPEATED_STATE_EVIDENCE"
            previous_confirmed = s
        results.append({"checkpoint_id": i, "expected_state_id": wanted, "status": status,
                        "observed_state_id": None if e is None else e[1],
                        "frame": None if e is None else e[2], "time_ms": None if e is None else e[3],
                        "state_matches": None if status == "UNKNOWN" else s == wanted,
                        "repeated_state": repeated})
    keys = ("MATCHED", "MISMATCH", "REPEATED_STATE_EVIDENCE", "UNKNOWN")
    counts = {k: sum(x["status"] == k for x in results) for k in keys}
    overall = ("REVIEW_REQUIRED" if counts["MISMATCH"] or counts["REPEATED_STATE_EVIDENCE"]
               else "UNKNOWN" if counts["UNKNOWN"] else "ALL_CHECKPOINTS_MATCHED")
    return {"status": overall, "counts": counts, "checkpoints": results, "visual_approval": False}


def main():
    try:
        result = review(sys.stdin.buffer.read(MAX_BYTES + 1))
    except (ValueError, TypeError, RecursionError, UnicodeError):
        print('{"status":"INVALID_INPUT","visual_approval":false}')
        return 2
    print(json.dumps(result))
    return 0 if result["status"] == "ALL_CHECKPOINTS_MATCHED" else 1


if __name__ == "__main__":
    sys.exit(main())
