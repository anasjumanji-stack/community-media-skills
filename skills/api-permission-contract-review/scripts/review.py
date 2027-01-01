"""Offline all-of permission contract and synthetic scenario review."""
import argparse
import json
import os
from pathlib import Path
import re
import stat
import sys

MAX_BYTES = 256 * 1024
MAX_ROUTES = 250
MAX_SCENARIOS = 2000
MAX_PERMISSIONS = 32
SEGMENT = re.compile(r"(?:[A-Za-z][A-Za-z0-9_-]{0,47}|\{[A-Za-z][A-Za-z0-9_]{0,47}\})\Z")
PERMISSION = re.compile(r"[A-Za-z][A-Za-z0-9_.:-]{0,63}\Z")
METHODS = ("GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "TRACE", "CONNECT")


class InputError(ValueError):
    pass


def read_local(name):
    if name == "-":
        data = sys.stdin.buffer.read(MAX_BYTES + 1)
    else:
        path = Path(name)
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


def valid_route(value):
    return isinstance(value, str) and len(value) <= 256 and value.startswith("/") and (
        value == "/" or all(SEGMENT.fullmatch(part) for part in value[1:].split("/")))


def valid_permissions(value):
    return (isinstance(value, list) and len(value) <= MAX_PERMISSIONS and
            all(isinstance(x, str) and PERMISSION.fullmatch(x) for x in value) and
            len(set(value)) == len(value))


def valid_common(record):
    return valid_route(record["route"]) and record["method"] in METHODS


def review(doc):
    if (not keys(doc, {"version", "routes", "scenarios"}) or
            type(doc["version"]) is not int or doc["version"] != 1 or
            not isinstance(doc["routes"], list) or not 1 <= len(doc["routes"]) <= MAX_ROUTES or
            not isinstance(doc["scenarios"], list) or len(doc["scenarios"]) > MAX_SCENARIOS):
        raise InputError("invalid_manifest")
    routes = {}
    coverage = {}
    issues = []
    for pos, record in enumerate(doc["routes"], 1):
        if (not keys(record, {"route", "method", "authentication_required", "permissions"}) or
                not valid_common(record) or type(record["authentication_required"]) is not bool or
                not valid_permissions(record["permissions"])):
            raise InputError("invalid_route_record")
        key = (record["route"], record["method"])
        if key in routes:
            raise InputError("duplicate_route")
        auth = record["authentication_required"]
        permissions = frozenset(record["permissions"])
        if not auth and permissions:
            raise InputError("public_route_with_permissions")
        routes[key] = (pos, auth, permissions, record["permissions"])
        coverage[key] = {"authenticated_allow": False, "anonymous_deny": False,
                         "anonymous_allow": False, "missing_single": set()}
    seen = set()
    for pos, scenario in enumerate(doc["scenarios"], 1):
        if (not keys(scenario, {"route", "method", "authenticated", "granted", "decision"}) or
                not valid_common(scenario) or type(scenario["authenticated"]) is not bool or
                not valid_permissions(scenario["granted"]) or scenario["decision"] not in ("allow", "deny")):
            raise InputError("invalid_scenario")
        key = (scenario["route"], scenario["method"])
        authenticated = scenario["authenticated"]
        grants = frozenset(scenario["granted"])
        decision = scenario["decision"]
        if not authenticated and grants:
            issues.append({"code": "anonymous_grants_invalid", "scenario_position": pos})
            continue
        signature = (key, authenticated, grants)
        if signature in seen:
            issues.append({"code": "duplicate_scenario", "scenario_position": pos})
        seen.add(signature)
        if key not in routes:
            issues.append({"code": "unknown_route_method", "scenario_position": pos})
            continue
        route_pos, auth_required, required, _ = routes[key]
        expected = "allow" if (not auth_required or (authenticated and required <= grants)) else "deny"
        if decision != expected:
            issues.append({"code": "decision_mismatch", "scenario_position": pos,
                           "route_position": route_pos, "expected_decision": expected})
            continue
        cov = coverage[key]
        if not authenticated:
            cov["anonymous_allow" if expected == "allow" else "anonymous_deny"] = True
        elif expected == "allow":
            cov["authenticated_allow"] = True
        else:
            missing = required - grants
            if len(missing) == 1:
                cov["missing_single"].update(missing)
    gaps = []
    for key, (pos, auth, required, order) in routes.items():
        cov = coverage[key]
        if auth:
            for needed in ("authenticated_allow", "anonymous_deny"):
                if not cov[needed]:
                    gaps.append({"code": "missing_" + needed, "route_position": pos})
            for permission_pos, permission in enumerate(order, 1):
                if permission not in cov["missing_single"]:
                    gaps.append({"code": "missing_single_permission_denial",
                                 "route_position": pos, "permission_position": permission_pos})
        elif not cov["anonymous_allow"]:
            gaps.append({"code": "missing_anonymous_allow", "route_position": pos})
    return {"design_consistent": not issues and not gaps, "route_count": len(routes),
            "scenario_count": len(doc["scenarios"]), "issues": issues,
            "coverage_gaps": gaps, "actual_enforcement_verified": False,
            "security_certified": False, "manual_review_required": True}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest")
    args = parser.parse_args(argv)
    try:
        report = review(read_local(args.manifest))
    except (InputError, OSError, OverflowError):
        print(json.dumps({"input_error": "invalid_or_unreadable_manifest"}))
        return 2
    print(json.dumps(report, indent=2))
    return 0 if report["design_consistent"] else 1


if __name__ == "__main__":
    sys.exit(main())
