"""Apply an explicitly authorized source keep-range edit map to existing SRT."""
import json
import re
import sys

LIMIT = 2 * 1024 * 1024
MAX_TIME = 359999999
MAX_CUES = 5000
TIME = r"([0-9]{2}):([0-5][0-9]):([0-5][0-9]),([0-9]{3})"
TIMES = re.compile(TIME + r" --> " + TIME)


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate key")
        result[key] = value
    return result


def integer(n):
    if type(n) is not int or not 0 <= n <= MAX_TIME:
        raise ValueError("invalid time")
    return n


def millis(parts):
    h, m, s, ms = map(int, parts)
    return ((h * 60 + m) * 60 + s) * 1000 + ms


def stamp(n):
    integer(n)
    h, n = divmod(n, 3600000)
    m, n = divmod(n, 60000)
    s, n = divmod(n, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{n:03d}"


def parse_srt(source):
    if type(source) is not str:
        raise ValueError("SRT text required")
    source = source.removeprefix("\ufeff").replace("\r\n", "\n")
    if any(ord(ch) < 32 and ch not in "\n\t" for ch in source):
        raise ValueError("unsupported control")
    if not source.strip():
        raise ValueError("empty SRT")
    blocks = source.strip("\n").split("\n\n")
    if len(blocks) > MAX_CUES:
        raise ValueError("too many cues")
    result, ids = [], set()
    for block in blocks:
        rows = block.split("\n")
        if not 3 <= len(rows) <= 202 or not re.fullmatch(r"[0-9]{1,9}", rows[0]):
            raise ValueError("invalid cue")
        ident = int(rows[0])
        if ident in ids:
            raise ValueError("duplicate cue ID")
        ids.add(ident)
        match = TIMES.fullmatch(rows[1])
        if not match or any(not line.strip() for line in rows[2:]) or sum(map(len, rows[2:])) > 10000:
            raise ValueError("invalid times or payload")
        start, end = millis(match.groups()[:4]), millis(match.groups()[4:])
        if end <= start or (result and start < result[-1][0]):
            raise ValueError("invalid interval/order")
        result.append((start, end, tuple(rows[2:])))
    return result


def parse_manifest(raw):
    if not 0 < len(raw) <= LIMIT:
        raise ValueError("manifest size")
    data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
    if type(data) is not dict or set(data) != {"srt", "keep", "partial"} or data["partial"] not in ("reject", "clip"):
        raise ValueError("manifest fields")
    cues = parse_srt(data["srt"])
    keep = data["keep"]
    if type(keep) is not list or not 1 <= len(keep) <= 100:
        raise ValueError("invalid edit count")
    segments = []
    destination = 0
    for row in keep:
        if type(row) is not list or len(row) != 2:
            raise ValueError("invalid keep range")
        a, b = map(integer, row)
        if b <= a or (segments and a < segments[-1][1]):
            raise ValueError("overlap/reordered range")
        segments.append((a, b, destination))
        destination += b - a
    integer(destination)
    return cues, segments, data["partial"], destination


def conform(raw):
    cues, segments, policy, duration = parse_manifest(raw)
    pieces, dropped, clipped, split = [], 0, 0, 0
    for start, end, lines in cues:
        hits = []
        for a, b, offset in segments:
            x, y = max(start, a), min(end, b)
            if x < y:
                hits.append((x, y, x - a + offset, y - a + offset, lines))
        if not hits:
            dropped += 1
            continue
        complete = len(hits) == 1 and hits[0][:2] == (start, end)
        if not complete:
            if policy == "reject":
                raise ValueError("cue intersects edit boundary")
            clipped += 1
        if len(hits) > 1:
            split += 1
        for _, _, x, y, payload in hits:
            pieces.append((x, y, payload))
            if len(pieces) > MAX_CUES:
                raise ValueError("too many retained pieces")
    if not pieces:
        raise ValueError("no retained cues")
    pieces.sort(key=lambda item: item[0])
    if any(not 0 <= a < b <= duration for a, b, _ in pieces):
        raise ValueError("destination bounds")
    text = "\n\n".join(f"{i}\n{stamp(a)} --> {stamp(b)}\n" + "\n".join(lines)
                       for i, (a, b, lines) in enumerate(pieces, 1)) + "\n"
    encoded = text.encode("utf-8")
    if len(encoded) > LIMIT or parse_srt(text) != pieces:
        raise ValueError("output verification failed")
    return encoded, {"ok": True, "input_cues": len(cues), "output_cues": len(pieces),
                     "dropped_cues": dropped, "boundary_cues": clipped,
                     "split_cues": split, "destination_ms": duration}


def main():
    try:
        result, receipt = conform(sys.stdin.buffer.read(LIMIT + 1))
    except (ValueError, TypeError, UnicodeError, RecursionError, OverflowError):
        print('{"ok":false,"reason":"invalid_input_or_unapproved_boundary"}', file=sys.stderr)
        return 2
    print(json.dumps(receipt), file=sys.stderr)
    sys.stdout.buffer.write(result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
