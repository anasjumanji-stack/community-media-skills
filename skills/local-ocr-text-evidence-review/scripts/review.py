"""Compare supplied OCR evidence to explicitly approved ordered text fragments."""
import json
import sys
import unicodedata

MAX_BYTES = 262144
DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
VOWELS = dict.fromkeys(range(0x064B, 0x0653), None)


def unique_pairs(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise ValueError("duplicate key")
        out[k] = v
    return out


def normalize(text, ignore_vowels):
    if type(text) is not str or len(text) > 100000:
        raise ValueError("invalid text")
    if any(unicodedata.category(ch).startswith("C") and ch not in "\r\n\t" for ch in text):
        raise ValueError("unsupported control")
    text = unicodedata.normalize("NFC", text).translate(DIGITS)
    if ignore_vowels:
        text = text.translate(VOWELS)
    return " ".join(text.split())


def wordlike(ch):
    return unicodedata.category(ch)[0] in "LMN" or ch == "_"


def find_fragment(haystack, needle, start):
    pos = haystack.find(needle, start)
    while pos >= 0:
        end = pos + len(needle)
        left_ok = pos == 0 or not (wordlike(needle[0]) and wordlike(haystack[pos - 1]))
        right_ok = end == len(haystack) or not (wordlike(needle[-1]) and wordlike(haystack[end]))
        if left_ok and right_ok:
            return pos
        pos = haystack.find(needle, pos + 1)
    return None


def review(raw):
    if not 0 < len(raw) <= MAX_BYTES:
        raise ValueError("input size")
    d = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_pairs)
    if type(d) is not dict or set(d) != {"ocr_status", "observed_text", "required_fragments", "ignore_arabic_vowels"}:
        raise ValueError("invalid fields")
    if type(d["ignore_arabic_vowels"]) is not bool or d["ocr_status"] not in ("available", "unavailable"):
        raise ValueError("invalid options")
    required = d["required_fragments"]
    if type(required) is not list or not 1 <= len(required) <= 100:
        raise ValueError("invalid fragment count")
    ignore = d["ignore_arabic_vowels"]
    needles = [normalize(n, ignore) for n in required]
    if any(not n or len(n) > 2000 for n in needles):
        raise ValueError("invalid fragment")
    if d["ocr_status"] == "unavailable":
        if d["observed_text"] is not None:
            raise ValueError("unavailable evidence must be null")
        return {"status": "UNKNOWN", "reason": "ocr_unavailable", "required_count":len(needles), "visual_approval":False}
    observed = d["observed_text"]
    haystack = normalize(observed, ignore)
    counts = {}
    for line in observed.splitlines():
        line = normalize(line, ignore)
        if line:
            counts[line] = counts.get(line, 0) + 1
    duplicates = sum(n-1 for n in counts.values() if n > 1)
    cursor = 0
    results = []
    for index, needle in enumerate(needles, 1):
        position = find_fragment(haystack, needle, cursor)
        if position is None:
            anywhere = find_fragment(haystack, needle, 0)
            status = "MISSING" if anywhere is None else "NOT_FOUND_IN_ORDER"
            results.append({"fragment_index":index, "status":status})
        else:
            cursor = position + len(needle)
            results.append({"fragment_index":index, "status":"MATCHED"})
    incomplete = any(r["status"] != "MATCHED" for r in results)
    result = "REVIEW_REQUIRED" if incomplete or duplicates else "ORDERED_FRAGMENTS_MATCHED"
    return {"status":result, "required_count":len(needles), "fragments":results,
            "duplicate_normalized_line_count":duplicates, "visual_approval":False}


def main():
    try:
        result = review(sys.stdin.buffer.read(MAX_BYTES+1))
    except (ValueError, TypeError, RecursionError, UnicodeError):
        print('{"status":"INVALID_INPUT","visual_approval":false}')
        return 2
    print(json.dumps(result, ensure_ascii=True))
    return 0 if result["status"] == "ORDERED_FRAGMENTS_MATCHED" else 1


if __name__ == "__main__":
    sys.exit(main())
