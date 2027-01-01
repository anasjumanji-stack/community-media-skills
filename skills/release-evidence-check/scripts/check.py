"""Check internal consistency of a local release evidence manifest."""
import argparse
from datetime import date
import json
import os
from pathlib import Path
import re
import stat
import sys

MAX_BYTES = 128 * 1024
MAX_ASSETS = 100
LABEL = re.compile(r"[A-Za-z][A-Za-z0-9_.-]{0,63}\Z")
DIGEST = re.compile(r"[a-f0-9]{64}\Z")
DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}\Z")


class InputError(ValueError):
    pass


def read_manifest(path):
    path = Path(path)
    if path.suffix.lower() != ".json" or ".." in path.parts:
        raise InputError("invalid_path")
    absolute = Path(os.path.abspath(path))
    if os.name != "posix" or not all(hasattr(os, s) for s in ("O_NOFOLLOW", "O_DIRECTORY", "O_NONBLOCK")):
        raise InputError("unsupported_platform")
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
                    raise InputError("duplicate_json_key")
                result[key] = value
            return result
        return json.loads(data.decode("utf-8"), object_pairs_hook=unique)
    except (ValueError, UnicodeError, RecursionError):
        raise InputError("invalid_json") from None


def matches(pattern, value):
    return isinstance(value, str) and bool(pattern.fullmatch(value))


def valid_date(value):
    if not matches(DATE, value):
        return False
    try:
        date.fromisoformat(value)
        return True
    except ValueError:
        return False


def valid_keys(value, required, optional=()):
    return isinstance(value, dict) and set(required) <= set(value) <= (set(required) | set(optional))


def check(doc):
    required = {"version", "release_id", "asset_ids", "artifact_sha256",
                "rights", "qa", "destination", "authorization", "publication"}
    if not valid_keys(doc, required) or type(doc["version"]) is not int or doc["version"] != 1:
        raise InputError("invalid_schema")
    issues, gaps = [], []
    def issue(code, position=None):
        record = {"code": code}
        if position is not None:
            record["position"] = position
        issues.append(record)
    def gap(code, position=None):
        record = {"code": code}
        if position is not None:
            record["position"] = position
        gaps.append(record)
    if not matches(LABEL, doc["release_id"]):
        issue("invalid_release_id")
    artifact = doc["artifact_sha256"]
    if not matches(DIGEST, artifact):
        issue("invalid_artifact_digest")
    assets = doc["asset_ids"]
    if (not isinstance(assets, list) or not 1 <= len(assets) <= MAX_ASSETS or
            not all(matches(LABEL, item) for item in assets)):
        raise InputError("invalid_asset_list")
    if len(set(assets)) != len(assets):
        issue("duplicate_asset")
    rights = doc["rights"]
    if not isinstance(rights, list) or len(rights) > MAX_ASSETS:
        raise InputError("invalid_rights_list")
    def record_evidence(record, needed, code, pos=None, date_key="reviewed_on"):
        ref, when = record.get("evidence_ref"), record.get(date_key)
        if needed and (ref is None or when is None):
            gap(code + "_evidence_missing", pos)
        if ref is not None and not matches(LABEL, ref):
            issue(code + "_reference_invalid", pos)
        if when is not None and not valid_date(when):
            issue(code + "_date_invalid", pos)
    seen = set()
    for pos, right in enumerate(rights, 1):
        if not valid_keys(right, {"asset_id", "basis", "state"}, {"evidence_ref", "reviewed_on"}):
            issue("invalid_rights_record", pos)
            continue
        asset = right["asset_id"]
        if not matches(LABEL, asset) or asset not in assets:
            issue("unknown_rights_asset", pos)
        elif asset in seen:
            issue("duplicate_rights_record", pos)
        else:
            seen.add(asset)
        if right["basis"] not in ("original", "licensed", "permission", "public_domain"):
            issue("invalid_rights_basis", pos)
        state = right["state"]
        if state not in ("reviewed", "pending", "rejected"):
            issue("invalid_rights_state", pos)
        elif state != "reviewed":
            gap("rights_not_reviewed", pos)
        record_evidence(right, state == "reviewed", "rights", pos)
    for pos, asset in enumerate(assets, 1):
        if asset not in seen:
            gap("missing_rights_record", pos)
    rights_complete = not issues and not gaps
    before = len(issues) + len(gaps)
    qa = doc["qa"]
    if not valid_keys(qa, {"state", "artifact_sha256"}, {"evidence_ref", "reviewed_on"}):
        issue("invalid_qa_record")
    else:
        state = qa["state"]
        if state not in ("pass", "pending", "fail"):
            issue("invalid_qa_state")
        elif state != "pass":
            gap("qa_not_passed")
        if qa["artifact_sha256"] != artifact:
            issue("qa_artifact_mismatch")
        record_evidence(qa, state == "pass", "qa")
    qa_complete = len(issues) + len(gaps) == before
    before = len(issues) + len(gaps)
    dest = doc["destination"]
    dest_fields = {"account_ref", "destination_ref"}
    valid_dest = valid_keys(dest, dest_fields) and all(matches(LABEL, dest[k]) for k in dest_fields)
    if not valid_dest:
        issue("invalid_destination")
    auth = doc["authorization"]
    if not valid_keys(auth, dest_fields | {"artifact_sha256", "state"}, {"evidence_ref", "reviewed_on"}):
        issue("invalid_authorization_record")
    else:
        state = auth["state"]
        if state not in ("approved", "pending", "denied"):
            issue("invalid_authorization_state")
        elif state != "approved":
            gap("authorization_not_approved")
        if not valid_dest or any(auth[key] != dest[key] for key in dest_fields):
            issue("authorization_destination_mismatch")
        if auth["artifact_sha256"] != artifact:
            issue("authorization_artifact_mismatch")
        record_evidence(auth, state == "approved", "authorization")
    authorization_complete = len(issues) + len(gaps) == before
    publication = doc["publication"]
    declared = "invalid"
    if valid_keys(publication, {"state"}) and publication["state"] == "not_claimed":
        declared = "not_claimed"
    elif isinstance(publication, dict) and publication.get("state") in ("submitted", "observed_public"):
        state = publication["state"]
        required = dest_fields | {"state", "artifact_sha256", "evidence_ref", "observed_on"}
        if state == "observed_public":
            required.add("public_ref")
        if not valid_keys(publication, required):
            issue("invalid_publication_record")
        else:
            declared = state
            if not valid_dest or any(publication[k] != dest[k] for k in dest_fields):
                issue("publication_destination_mismatch")
            if publication["artifact_sha256"] != artifact:
                issue("publication_artifact_mismatch")
            record_evidence(publication, True, "publication", date_key="observed_on")
            if state == "observed_public" and not matches(LABEL, publication["public_ref"]):
                issue("invalid_public_reference")
            if not all((rights_complete, qa_complete, authorization_complete)):
                issue("publication_claim_without_complete_records")
    else:
        issue("invalid_publication_record")
    return {
        "consistent": not issues and not gaps,
        "asset_count": len(assets),
        "rights_records_complete": rights_complete,
        "qa_record_complete": qa_complete,
        "authorization_record_complete": authorization_complete,
        "declared_publication_state": declared,
        "external_publication_verified": False,
        "legal_clearance_verified": False,
        "underlying_evidence_verified": False,
        "manual_review_required": True,
        "issues": issues, "gaps": gaps,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest")
    args = parser.parse_args(argv)
    try:
        report = check(read_manifest(args.manifest))
    except (OSError, InputError, OverflowError):
        print(json.dumps({"input_error": "invalid_or_unreadable_manifest"}))
        return 2
    print(json.dumps(report, indent=2))
    return 0 if report["consistent"] else 1


if __name__ == "__main__":
    sys.exit(main())
