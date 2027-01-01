"""Offline numerical overlap and pair completeness review."""
import argparse
from collections import defaultdict
import json
import os
from pathlib import Path
import re
import stat
import sys

MAX_BYTES = 256 * 1024
MAX_RECORDS = 1000
MAX_NUMBER = 100000
MAX_EXAMPLES = 200
PAIR = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,63}\Z")
ROLES = ("question", "answer")


class InputError(ValueError):
    pass


def read_local(path):
    path = Path(path)
    if path.suffix.lower() != ".json" or ".." in path.parts:
        raise InputError("invalid_path")
    if os.name != "posix" or not all(hasattr(os, key) for key in
                                     ("O_DIRECTORY", "O_NOFOLLOW", "O_NONBLOCK")):
        raise InputError("unsupported_platform")
    absolute = Path(os.path.abspath(path))
    current = os.open("/", os.O_RDONLY | os.O_DIRECTORY)
    try:
        for part in absolute.parts[1:-1]:
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                            dir_fd=current)
            os.close(current)
            current = child
        fd = os.open(absolute.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                     dir_fd=current)
        with os.fdopen(fd, "rb") as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise InputError("not_single_regular_file")
            if info.st_size > MAX_BYTES:
                raise InputError("file_too_large")
            data = stream.read(MAX_BYTES + 1)
    finally:
        os.close(current)
    if len(data) > MAX_BYTES:
        raise InputError("file_too_large")
    try:
        def unique(pairs):
            result = {}
            for key, value in pairs:
                if key in result:
                    raise InputError("duplicate_key")
                result[key] = value
            return result
        return json.loads(data.decode("utf-8"), object_pairs_hook=unique)
    except (ValueError, UnicodeError, RecursionError):
        raise InputError("invalid_json") from None


def valid_range(value):
    if not isinstance(value, dict) or set(value) != {"chapter", "first", "last"}:
        return False
    return (all(type(n) is int and 1 <= n <= MAX_NUMBER for n in value.values())
            and value["first"] <= value["last"])


def analyze(doc):
    if (not isinstance(doc, dict) or set(doc) != {"version", "records"} or
            type(doc.get("version")) is not int or doc["version"] != 1 or
            not isinstance(doc["records"], list) or
            not 1 <= len(doc["records"]) <= MAX_RECORDS):
        raise InputError("invalid_manifest")
    errors = []
    unresolved = []
    pairs = defaultdict(lambda: defaultdict(list))
    chapters = defaultdict(list)
    resolved_by_position = {}
    partner_mismatches = []
    for pos, rec in enumerate(doc["records"], 1):
        if not isinstance(rec, dict) or set(rec) != {"pair_id", "role", "range"}:
            errors.append({"code": "invalid_record", "position": pos})
            continue
        pair, role, interval = rec["pair_id"], rec["role"], rec["range"]
        if not isinstance(pair, str) or not PAIR.fullmatch(pair):
            errors.append({"code": "invalid_pair_id", "position": pos})
            continue
        if role not in ROLES:
            errors.append({"code": "invalid_role", "position": pos})
            continue
        pairs[pair][role].append(pos)
        if interval is None:
            unresolved.append(pos)
        elif not valid_range(interval):
            errors.append({"code": "invalid_range", "position": pos})
        else:
            resolved_by_position[pos] = (interval["chapter"], interval["first"], interval["last"])
            chapters[interval["chapter"]].append(
                (interval["first"], interval["last"], pos, pair, role))
    for roles in pairs.values():
        positions = sorted(p for group in roles.values() for p in group)
        for role in ROLES:
            items = roles.get(role, [])
            if not items:
                errors.append({"code": "missing_role", "role": role,
                               "positions": positions})
            elif len(items) > 1:
                errors.append({"code": "duplicate_role", "role": role,
                               "positions": items})
        if all(len(roles.get(role, [])) == 1 for role in ROLES):
            q, a = (roles[role][0] for role in ROLES)
            if q in resolved_by_position and a in resolved_by_position and resolved_by_position[q] != resolved_by_position[a]:
                partner_mismatches.append({"code": "partner_range_mismatch", "positions": sorted([q, a])})
    categories = {name: {"count": 0, "examples": []} for name in
                  ("independent_pair", "within_pair_partner", "within_pair_duplicate_role")}
    for chapter, intervals in sorted(chapters.items()):
        intervals.sort()
        for i, (start, end, pos, pair, role) in enumerate(intervals):
            for next_start, next_end, next_pos, next_pair, next_role in intervals[i+1:]:
                if next_start > end:
                    break
                category = ("independent_pair" if pair != next_pair else
                            "within_pair_partner" if role != next_role else
                            "within_pair_duplicate_role")
                entry = categories[category]
                entry["count"] += 1
                if len(entry["examples"]) < MAX_EXAMPLES:
                    entry["examples"].append({
                        "positions": sorted([pos, next_pos]),
                        "chapter": chapter,
                        "shared_first": max(start, next_start),
                        "shared_last": min(end, next_end),
                    })
    return {
        "review_clear": not errors and not unresolved and not partner_mismatches and not categories["independent_pair"]["count"],
        "record_count": len(doc["records"]),
        "declared_pair_count": len(pairs),
        "resolved_record_count": sum(map(len, chapters.values())),
        "structural_issues": errors,
        "unresolved_positions": unresolved,
        "partner_range_mismatches": partner_mismatches,
        "overlaps": categories,
        "actual_recitation_verified": False,
        "content_originality_verified": False,
        "manual_review_required": True,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ledger")
    args = parser.parse_args(argv)
    try:
        result = analyze(read_local(args.ledger))
    except (InputError, OSError, OverflowError):
        print(json.dumps({"input_error": "invalid_or_unreadable_ledger"}))
        return 2
    print(json.dumps(result, indent=2))
    return 0 if result["review_clear"] else 1


if __name__ == "__main__":
    sys.exit(main())
