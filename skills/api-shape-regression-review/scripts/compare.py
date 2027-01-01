"""Compare two sanitized local API shape inventories."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import re
import stat
import sys

MAX_BYTES = 256 * 1024
MAX_ENDPOINTS = 250
MAX_RESPONSES = 40
MAX_FIELDS = 200
MAX_TOTAL_FIELDS = 5000
MAX_EXAMPLES = 500
SEGMENT = re.compile(r"(?:[A-Za-z][A-Za-z0-9_-]{0,47}|\{[A-Za-z][A-Za-z0-9_]{0,47}\})\Z")
FIELD = re.compile(r"[A-Za-z_][A-Za-z0-9_]*(?:\[\])?(?:\.[A-Za-z_][A-Za-z0-9_]*(?:\[\])?)*\Z")
METHODS = ("GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "TRACE", "CONNECT")
TYPES = ("null", "boolean", "integer", "number", "string", "array", "object")


class InputError(ValueError):
    pass


def read_bytes(path):
    if path == "-":
        data = sys.stdin.buffer.read(MAX_BYTES + 1)
    else:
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
    return data


def load(path):
    try:
        def unique(pairs):
            result = {}
            for key, value in pairs:
                if key in result:
                    raise InputError("duplicate_key")
                result[key] = value
            return result
        return json.loads(read_bytes(path).decode("utf-8"), object_pairs_hook=unique)
    except (ValueError, UnicodeError, RecursionError):
        raise InputError("invalid_json_or_input") from None


def keys(value, expected):
    return isinstance(value, dict) and set(value) == set(expected)


def valid_route(value):
    return isinstance(value, str) and len(value) <= 256 and value.startswith("/") and (
        value == "/" or all(SEGMENT.fullmatch(part) for part in value[1:].split("/")))


def normalize(doc):
    if (not keys(doc, {"version", "endpoints"}) or type(doc["version"]) is not int or
            doc["version"] != 1 or not isinstance(doc["endpoints"], list) or
            len(doc["endpoints"]) > MAX_ENDPOINTS):
        raise InputError("invalid_manifest")
    result = {}
    field_count = 0
    for epos, entry in enumerate(doc["endpoints"], 1):
        if (not keys(entry, {"route", "method", "responses"}) or
                not valid_route(entry["route"]) or entry["method"] not in METHODS or
                not isinstance(entry["responses"], list) or
                not 1 <= len(entry["responses"]) <= MAX_RESPONSES):
            raise InputError("invalid_endpoint")
        route = (entry["route"], entry["method"])
        if route in result:
            raise InputError("duplicate_endpoint")
        statuses = {}
        for spos, response in enumerate(entry["responses"], 1):
            if (not keys(response, {"status", "fields"}) or type(response["status"]) is not int or
                    not 100 <= response["status"] <= 599 or
                    not isinstance(response["fields"], list) or len(response["fields"]) > MAX_FIELDS):
                raise InputError("invalid_response")
            status = response["status"]
            if status in statuses:
                raise InputError("duplicate_status")
            fields = {}
            for fpos, f in enumerate(response["fields"], 1):
                field_count += 1
                if field_count > MAX_TOTAL_FIELDS:
                    raise InputError("too_many_fields")
                if not keys(f, {"path", "types", "observed_missing"}):
                    raise InputError("invalid_field")
                name, types, missing = f["path"], f["types"], f["observed_missing"]
                if (not isinstance(name, str) or len(name) > 128 or not FIELD.fullmatch(name) or
                        not isinstance(types, list) or not 1 <= len(types) <= len(TYPES) or
                        not all(isinstance(t, str) and t in TYPES for t in types) or
                        len(set(types)) != len(types) or
                        (missing is not None and type(missing) is not bool)):
                    raise InputError("invalid_field")
                if name in fields:
                    raise InputError("duplicate_field")
                fields[name] = (fpos, frozenset(types), missing)
            statuses[status] = (spos, fields)
        result[route] = (epos, statuses)
    return result


def compare(before_doc, after_doc):
    before, after = normalize(before_doc), normalize(after_doc)
    counts = Counter()
    examples = []
    def add(code, old=None, new=None, **detail):
        counts[code] += 1
        if len(examples) < MAX_EXAMPLES:
            finding = {"code": code}
            if old is not None:
                finding["baseline_position"] = old
            if new is not None:
                finding["candidate_position"] = new
            finding.update(detail)
            examples.append(finding)
    for route in sorted(before.keys() | after.keys()):
        if route not in before:
            add("endpoint_added", new=[after[route][0]])
            continue
        if route not in after:
            add("endpoint_removed", old=[before[route][0]])
            continue
        oe, old_statuses = before[route]
        ne, new_statuses = after[route]
        for status in sorted(old_statuses.keys() | new_statuses.keys()):
            if status not in old_statuses:
                add("status_added", new=[ne, new_statuses[status][0]], status=status)
                continue
            if status not in new_statuses:
                add("status_removed", old=[oe, old_statuses[status][0]], status=status)
                continue
            os_, old_fields = old_statuses[status]
            ns, new_fields = new_statuses[status]
            for name in sorted(old_fields.keys() | new_fields.keys()):
                if name not in old_fields:
                    add("field_added", new=[ne, ns, new_fields[name][0]], status=status)
                    continue
                if name not in new_fields:
                    add("field_removed", old=[oe, os_, old_fields[name][0]], status=status)
                    continue
                of, ot, om = old_fields[name]
                nf, nt, nm = new_fields[name]
                detail = {"old": [oe, os_, of], "new": [ne, ns, nf], "status": status}
                if nt - ot:
                    add("field_types_added", **detail, types=sorted(nt - ot))
                if ot - nt:
                    add("field_types_removed", **detail, types=sorted(ot - nt))
                if om is False and nm is True:
                    add("new_observed_missingness", **detail)
                elif om is True and nm is False:
                    add("observed_missingness_no_longer_seen", **detail)
                elif om is not nm and (om is None or nm is None):
                    add("missingness_measurement_changed", **detail)
    total = sum(counts.values())
    return {"no_reported_differences": total == 0,
            "baseline_endpoint_count": len(before), "candidate_endpoint_count": len(after),
            "finding_counts": dict(sorted(counts.items())), "total_findings": total,
            "examples": examples, "omitted_examples": max(0, total - len(examples)),
            "breaking_change_verified": False, "live_api_verified": False,
            "manual_review_required": True}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline")
    parser.add_argument("candidate")
    args = parser.parse_args(argv)
    try:
        if args.baseline == args.candidate == "-":
            raise InputError("two_stdin_inputs")
        result = compare(load(args.baseline), load(args.candidate))
    except (InputError, OSError, OverflowError):
        print(json.dumps({"input_error": "invalid_or_unreadable_inventory"}))
        return 2
    print(json.dumps(result, indent=2))
    return 0 if result["no_reported_differences"] else 1


if __name__ == "__main__":
    sys.exit(main())
