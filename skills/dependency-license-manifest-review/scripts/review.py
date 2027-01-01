"""Offline provenance manifest triage. Does not interpret license terms."""
import datetime as dt
import ipaddress
import json
import re
import sys
from urllib.parse import urlsplit

MAX_INPUT = 1_048_576
MAX_ROWS = 1000
ROW = {"name", "version", "artifact", "declared_spdx", "source_url", "evidence_date",
       "commercial_use", "license_documentation", "attribution"}


def duplicate_keys(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise ValueError("duplicate field")
        out[k] = v
    return out


def exact(obj, keys):
    if not isinstance(obj, dict) or set(obj) != keys:
        raise ValueError("unexpected fields")


def label(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_./+@:-]{1,120}", value):
        raise ValueError("invalid manifest label")
    if value.startswith(("/", ".")) or ".." in value:
        raise ValueError("local path is not a manifest label")
    return value


def date(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValueError("invalid evidence date")
    result = dt.date.fromisoformat(value)
    if not 1970 <= result.year <= 2099:
        raise ValueError("invalid date range")
    return result


def enum(value, options):
    if not isinstance(value, str) or value not in options:
        raise ValueError("invalid declaration")
    return value


def source(value):
    if value is None:
        return None
    if not isinstance(value, str) or not re.fullmatch(r"https://[A-Za-z0-9.-]+(?:/[A-Za-z0-9._~/-]*)?", value) or len(value) > 500:
        raise ValueError("only plain HTTPS public project links")
    u = urlsplit(value)
    host = u.hostname or ""
    if "." not in host or any(not v or not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", v)
                              for v in host.split(".")):
        raise ValueError("invalid host")
    if host.endswith((".local", ".internal", ".localhost", ".home", ".lan", ".corp", ".test", ".invalid")):
        raise ValueError("nonpublic host")
    try:
        ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        raise ValueError("IP addresses are not accepted")
    if not re.fullmatch(r"[a-z]{2,63}", host.rsplit(".", 1)[-1]):
        raise ValueError("public-style domain required")
    if any(part in (".", "..") for part in u.path.split("/")):
        raise ValueError("path traversal")
    return value


def evaluate(data):
    exact(data, {"as_of_date", "max_evidence_age_days", "dependencies"})
    as_of = date(data["as_of_date"])
    max_age = data["max_evidence_age_days"]
    if type(max_age) is not int or not 0 <= max_age <= 3650:
        raise ValueError("invalid freshness limit")
    rows = data["dependencies"]
    if not isinstance(rows, list) or not 1 <= len(rows) <= MAX_ROWS:
        raise ValueError("expected 1–1000 dependencies")
    reviewed = []
    seen = set()
    for row in rows:
        exact(row, ROW)
        name, version, artifact = (label(row[key]) for key in ("name", "version", "artifact"))
        identity = (name, version, artifact)
        if identity in seen:
            raise ValueError("duplicate manifest artifact")
        seen.add(identity)
        spdx = row["declared_spdx"]
        if spdx is not None and (not isinstance(spdx, str) or not re.fullmatch(r"[A-Za-z0-9 .()+:-]{1,300}", spdx) or not spdx.strip()):
            raise ValueError("invalid declared SPDX label")
        url = source(row["source_url"])
        evidence = None if row["evidence_date"] is None else date(row["evidence_date"])
        age = None if evidence is None else (as_of - evidence).days
        if age is not None and age < 0:
            raise ValueError("evidence date in future")
        commercial = enum(row["commercial_use"], ("yes", "no", "unknown"))
        license_doc = enum(row["license_documentation"], ("available", "missing", "unknown"))
        attribution = enum(row["attribution"], ("required", "not-required", "unknown", "missing"))
        flags = []
        if spdx is None or spdx.strip().upper() in ("NONE", "NOASSERTION", "UNKNOWN"):
            flags.append("license_declaration_missing_or_unknown")
        if url is None:
            flags.append("source_link_missing")
        if age is None:
            flags.append("evidence_date_missing")
        elif age > max_age:
            flags.append("evidence_stale")
        if commercial == "unknown":
            flags.append("commercial_use_unknown")
        elif commercial == "no":
            flags.append("commercial_use_declared_restricted")
        if license_doc != "available":
            flags.append("license_documentation_" + license_doc)
        if attribution in ("unknown", "missing"):
            flags.append("attribution_" + attribution)
        elif attribution == "required":
            flags.append("attribution_obligation_review")
        # Retain only the explicitly provided metadata. Never claim verified legality.
        reviewed.append(dict(row, evidence_age_days=age, review_flags=flags))
    return {"dependency_count": len(reviewed), "flagged_count": sum(bool(r["review_flags"]) for r in reviewed),
            "records": reviewed, "source_links_verified": False,
            "commercial_permissions_verified": False, "legal_clearance": False}


def parse(raw):
    if len(raw) > MAX_INPUT:
        raise ValueError("input exceeds limit")
    try:
        return evaluate(json.loads(raw, object_pairs_hook=duplicate_keys))
    except (RecursionError, OverflowError):
        raise ValueError("invalid input") from None


def main():
    try:
        result = parse(sys.stdin.buffer.read(MAX_INPUT + 1))
    except (ValueError, UnicodeError):
        print("Invalid dependency manifest; verify schema, source URL, dates and declarations.", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=True, allow_nan=False, indent=2))
    return 3 if result["flagged_count"] else 0


if __name__ == "__main__":
    sys.exit(main())
