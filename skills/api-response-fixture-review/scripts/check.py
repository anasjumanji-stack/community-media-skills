"""Offline synthetic API response fixture shape contract review."""
import argparse
import json
import os
from pathlib import Path
import re
import stat
import sys

MAX_BYTES = 256 * 1024
MAX_STATUSES = 40
MAX_FIXTURES = 250
MAX_FIELDS = 200
MAX_TOTAL_FIELDS = 5000
FIELD = re.compile(r"[A-Za-z_][A-Za-z0-9_]*(?:\[\])?(?:\.[A-Za-z_][A-Za-z0-9_]*(?:\[\])?)*\Z")
ID = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,63}\Z")
TYPES = ("null", "boolean", "integer", "number", "string", "array", "object")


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


def keys(value, expected):
    return isinstance(value, dict) and set(value) == set(expected)


def valid_path(value):
    return isinstance(value, str) and len(value) <= 128 and bool(FIELD.fullmatch(value))


def valid_status(value):
    return type(value) is int and 100 <= value <= 599


def check(doc):
    if (not keys(doc, {"version", "unknown_fields", "expectations", "fixtures"}) or
            type(doc["version"]) is not int or doc["version"] != 1 or
            doc["unknown_fields"] not in ("allow", "reject") or
            not isinstance(doc["expectations"], list) or
            not 1 <= len(doc["expectations"]) <= MAX_STATUSES or
            not isinstance(doc["fixtures"], list) or len(doc["fixtures"]) > MAX_FIXTURES):
        raise InputError("invalid_manifest")
    expected = {}
    total_fields = 0
    for pos, status in enumerate(doc["expectations"], 1):
        if (not keys(status, {"status", "fields"}) or not valid_status(status["status"]) or
                not isinstance(status["fields"], list) or len(status["fields"]) > MAX_FIELDS):
            raise InputError("invalid_expected_status")
        code = status["status"]
        if code in expected:
            raise InputError("duplicate_expected_status")
        fields = {}
        for fp, field in enumerate(status["fields"], 1):
            total_fields += 1
            if total_fields > MAX_TOTAL_FIELDS:
                raise InputError("too_many_fields")
            if not keys(field, {"path", "required", "types"}) or not valid_path(field["path"]):
                raise InputError("invalid_expected_field")
            path, required, types = field["path"], field["required"], field["types"]
            if (type(required) is not bool or not isinstance(types, list) or
                    not 1 <= len(types) <= len(TYPES) or
                    not all(isinstance(t, str) and t in TYPES for t in types) or
                    len(set(types)) != len(types)):
                raise InputError("invalid_expected_field")
            if path in fields:
                raise InputError("duplicate_expected_field")
            fields[path] = (fp, required, frozenset(types))
        expected[code] = (pos, fields)
    seen_ids = set()
    observed = set()
    results = []
    for pos, fixture in enumerate(doc["fixtures"], 1):
        if (not keys(fixture, {"id", "status", "fields"}) or
                not isinstance(fixture["id"], str) or not ID.fullmatch(fixture["id"]) or
                not valid_status(fixture["status"]) or not isinstance(fixture["fields"], list) or
                len(fixture["fields"]) > MAX_FIELDS):
            raise InputError("invalid_fixture")
        if fixture["id"] in seen_ids:
            raise InputError("duplicate_fixture_id")
        seen_ids.add(fixture["id"])
        actual = {}
        for fp, field in enumerate(fixture["fields"], 1):
            total_fields += 1
            if total_fields > MAX_TOTAL_FIELDS:
                raise InputError("too_many_fields")
            if (not keys(field, {"path", "type"}) or not valid_path(field["path"]) or
                    field["type"] not in TYPES + ("unknown",)):
                raise InputError("invalid_fixture_field")
            path = field["path"]
            if path in actual:
                raise InputError("duplicate_fixture_field")
            actual[path] = (fp, field["type"])
        issues, notices = [], []
        code = fixture["status"]
        if code not in expected:
            issues.append({"code": "unexpected_response_status"})
        else:
            observed.add(code)
            ep, contract = expected[code]
            for path, (fp, required, allowed) in contract.items():
                if path not in actual:
                    if required:
                        issues.append({"code": "required_field_missing", "expected_position": [ep, fp]})
                    continue
                ap, kind = actual[path]
                if kind == "unknown":
                    issues.append({"code": "field_type_unverified", "field_position": ap,
                                   "expected_position": [ep, fp]})
                elif kind not in allowed:
                    issues.append({"code": "field_type_mismatch", "field_position": ap,
                                   "expected_position": [ep, fp]})
            for path, (fp, _) in actual.items():
                if path not in contract:
                    item = {"code": "unexpected_field", "field_position": fp}
                    (notices if doc["unknown_fields"] == "allow" else issues).append(item)
        results.append({"position": pos, "status": code, "match": not issues,
                        "issues": issues, "notices": notices})
    uncovered = [{"code": "status_not_covered", "expected_position": expected[code][0]}
                 for code in expected if code not in observed]
    return {"fixtures_match_contract": not uncovered and all(r["match"] for r in results),
            "fixture_count": len(results), "covered_status_count": len(observed),
            "uncovered_expectations": uncovered, "fixtures": results,
            "actual_api_verified": False, "security_verified": False,
            "manual_review_required": True}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest")
    args = parser.parse_args(argv)
    try:
        report = check(read_local(args.manifest))
    except (InputError, OSError, OverflowError):
        print(json.dumps({"input_error": "invalid_or_unreadable_manifest"}))
        return 2
    print(json.dumps(report, indent=2))
    return 0 if report["fixtures_match_contract"] else 1


if __name__ == "__main__":
    sys.exit(main())
