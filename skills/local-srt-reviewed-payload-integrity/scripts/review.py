import json
import re
import sys
import unicodedata

LIMIT = 2 * 1024 * 1024
STAMP = r"([0-9]{2}):([0-5][0-9]):([0-5][0-9]),([0-9]{3})"
TIMES = re.compile(STAMP + r" --> " + STAMP)


def unique(pairs):
    d = {}
    for k, v in pairs:
        if k in d:
            raise ValueError("duplicate JSON key")
        d[k] = v
    return d


def ms(parts):
    h, m, s, f = map(int, parts)
    return ((h * 60 + m) * 60 + s) * 1000 + f


def parse(s):
    if type(s) is not str:
        raise ValueError("SRT required")
    s = s.removeprefix("\ufeff").replace("\r\n", "\n")
    if not s.strip() or any(unicodedata.category(ch) in ("Cc", "Cs") and ch not in "\n\t" for ch in s):
        raise ValueError("empty or unsupported control")
    blocks = s.strip("\n").split("\n\n")
    if len(blocks) > 5000:
        raise ValueError("cue count")
    result, ids, previous = [], set(), -1
    for block in blocks:
        lines = block.split("\n")
        if not 3 <= len(lines) <= 202 or not re.fullmatch(r"[0-9]{1,9}", lines[0]):
            raise ValueError("cue ID")
        cue_id = lines[0]
        if int(cue_id) in ids:
            raise ValueError("duplicate numeric cue ID")
        ids.add(int(cue_id))
        m, payload = TIMES.fullmatch(lines[1]), tuple(lines[2:])
        if not m or any(not x.strip() for x in payload) or sum(map(len, payload)) > 10000:
            raise ValueError("invalid payload/times")
        a, b = ms(m.groups()[:4]), ms(m.groups()[4:])
        if a >= b or a < previous:
            raise ValueError("interval/order")
        previous = a
        result.append((cue_id, a, b, payload))
    return result


def review(raw):
    if not 0 < len(raw) <= LIMIT:
        raise ValueError("input size")
    d = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
    if type(d) is not dict or set(d) != {"approved_srt", "revised_srt"}:
        raise ValueError("fields")
    a = parse(d["approved_srt"])
    if d["revised_srt"] is None:
        return {"status": "UNKNOWN", "reason": "revised_track_unavailable", "visual_approval": False}
    b = parse(d["revised_srt"])
    ai, bi = {x[0]: x for x in a}, {x[0]: x for x in b}
    common = set(ai) & set(bi)
    apos, bpos = {x[0]: i for i, x in enumerate(a, 1)}, {x[0]: i for i, x in enumerate(b, 1)}
    missing, added = [apos[k] for k in ai if k not in common], [bpos[k] for k in bi if k not in common]
    order_matches = [k for k in ai if k in common] == [k for k in bi if k in common]
    changed, timing = [], []
    for k, x in ai.items():
        if k not in common:
            continue
        y = bi[k]
        pair = {"approved_ordinal": apos[k], "revised_ordinal": bpos[k]}
        if x[3] != y[3]:
            changed.append(pair)
        if x[1:3] != y[1:3]:
            timing.append(pair)
    return {"status": "REVIEW_REQUIRED" if missing or added or changed or not order_matches else "PAYLOAD_MATCHED",
            "approved_cues": len(a), "revised_cues": len(b), "common_order_matches": order_matches,
            "missing_approved_ordinals": missing, "added_revised_ordinals": added,
            "changed_payload_ordinals": changed, "changed_timing_ordinals": timing,
            "visual_approval": False}


def main():
    try:
        out = review(sys.stdin.buffer.read(LIMIT + 1))
    except (ValueError, TypeError, RecursionError, UnicodeError):
        print('{"status":"INVALID_INPUT","visual_approval":false}')
        return 2
    print(json.dumps(out))
    return 0 if out["status"] == "PAYLOAD_MATCHED" else 1


if __name__ == "__main__":
    sys.exit(main())
