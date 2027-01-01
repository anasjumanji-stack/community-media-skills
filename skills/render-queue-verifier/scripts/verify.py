"""Read-only local render queue checkpoint verification."""
import argparse
import hashlib
import json
import math
import os
from pathlib import PurePath
import re
import stat
import sys

MAX_MANIFEST = 256 * 1024
MAX_JOBS = 200
MAX_FILE = 512 * 1024 * 1024
MAX_TOTAL = 1024 * 1024 * 1024
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}\Z")
PART = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}\Z")
SHA = re.compile(r"[0-9a-f]{64}\Z")
REF = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}\Z")
SUFFIXES = {".mp4", ".mov", ".webm", ".mkv", ".png", ".jpg", ".jpeg"}


class QueueError(ValueError):
    pass


def relative_parts(path):
    if not isinstance(path, str) or len(path) > 512:
        raise QueueError("invalid_relative_path")
    parts = path.split("/")
    if len(parts) > 16 or any(not PART.fullmatch(p) or p in (".", "..") for p in parts):
        raise QueueError("invalid_relative_path")
    return parts


def open_relative(root_fd, path):
    """Open only through non-symlink directory and file descriptors."""
    parts = relative_parts(path)
    current = os.dup(root_fd)
    try:
        for part in parts[:-1]:
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                            dir_fd=current)
            os.close(current)
            current = child
        fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                     dir_fd=current)
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            os.close(fd)
            raise QueueError("not_single_regular_file")
        return fd, info
    finally:
        os.close(current)


def open_root(path):
    # Reject symlinks in every component, not just the final one.
    if os.name != "posix" or not all(hasattr(os, f) for f in
                                    ("O_NOFOLLOW", "O_DIRECTORY", "O_NONBLOCK")):
        raise QueueError("unsupported_platform")
    if ".." in PurePath(path).parts:
        raise QueueError("parent_traversal")
    absolute = os.path.abspath(path)
    current = os.open("/", os.O_RDONLY | os.O_DIRECTORY)
    try:
        for part in absolute.split("/")[1:]:
            if not part:
                continue
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                            dir_fd=current)
            os.close(current)
            current = child
    except BaseException:
        os.close(current)
        raise
    return current


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise QueueError("duplicate_json_key")
        result[key] = value
    return result


def read_manifest(root_fd, name):
    if not isinstance(name, str) or not name.lower().endswith(".json"):
        raise QueueError("expected_json_manifest")
    fd, info = open_relative(root_fd, name)
    with os.fdopen(fd, "rb") as stream:
        if info.st_size > MAX_MANIFEST:
            raise QueueError("manifest_too_large")
        data = stream.read(MAX_MANIFEST + 1)
    if len(data) > MAX_MANIFEST:
        raise QueueError("manifest_too_large")
    try:
        document = json.loads(data.decode("utf-8"), object_pairs_hook=unique_keys,
                              parse_constant=lambda _: (_ for _ in ()).throw(QueueError("invalid_json_number")))
    except (UnicodeError, json.JSONDecodeError, RecursionError):
        raise QueueError("invalid_json") from None
    if (not isinstance(document, dict) or set(document) != {"version", "jobs"} or
            type(document["version"]) is not int or document["version"] != 1 or
            not isinstance(document["jobs"], list) or
            not 1 <= len(document["jobs"]) <= MAX_JOBS):
        raise QueueError("invalid_manifest")
    return document["jobs"]


def metadata_valid(meta):
    if not isinstance(meta, dict) or not set(meta) <= {"width", "height", "fps", "duration_ms"}:
        return False
    for key, value in meta.items():
        if key == "fps":
            if type(value) not in (int, float) or not 0 < value <= 240:
                return False
        elif type(value) is not int or not 0 < value <= (21600000 if key == "duration_ms" else 16384):
            return False
    return True


def verify(root_fd, jobs):
    rows = []
    ids, outputs, hashes, claims = {}, {}, {}, {}
    total = 0
    for pos, job in enumerate(jobs, 1):
        row = {"position": pos, "issues": [], "local_verified": False,
               "remote_publication_verified": False, "resume": "hold"}
        rows.append(row)
        def issue(code):
            if code not in row["issues"]:
                row["issues"].append(code)
        def distinct(seen, key, code):
            if key in seen:
                issue(code)
                previous = seen[key]
                if code not in previous["issues"]:
                    previous["issues"].append(code)
            else:
                seen[key] = row
        if not isinstance(job, dict) or not set(job) <= {
                "id", "output", "state", "sha256", "expected", "reported", "publication"}:
            issue("invalid_job")
            continue
        uid, output, state = job.get("id"), job.get("output"), job.get("state")
        if not isinstance(uid, str) or not ID.fullmatch(uid):
            issue("invalid_id")
        else:
            row["id"] = uid
            distinct(ids, uid, "duplicate_id")
        try:
            relative_parts(output)
            if PurePath(output).suffix.lower() not in SUFFIXES:
                raise QueueError("unsupported_output_suffix")
            distinct(outputs, output, "duplicate_output")
        except QueueError as exc:
            issue(str(exc))
            continue
        if not isinstance(state, str) or state not in {"pending", "failed", "completed"}:
            issue("invalid_state")
            continue
        row["state"] = state
        expected, reported = job.get("expected", {}), job.get("reported", {})
        if not metadata_valid(expected) or not metadata_valid(reported):
            issue("invalid_metadata")
        elif state == "completed" and any(reported.get(k) != v for k, v in expected.items()):
            issue("reported_metadata_mismatch")
        publication = job.get("publication", {"state": "none"})
        claimed = False
        if (not isinstance(publication, dict) or
                publication.get("state") not in ("none", "claimed") or
                set(publication) != ({"state", "reference"} if publication.get("state") == "claimed" else {"state"})):
            issue("invalid_publication")
        elif publication["state"] == "claimed":
            claimed = True
            ref = publication["reference"]
            if not isinstance(ref, str) or not REF.fullmatch(ref):
                issue("invalid_claim_reference")
            else:
                distinct(claims, ref, "duplicate_publication_reference")
        expected_hash = job.get("sha256")
        if (expected_hash is not None and
                (not isinstance(expected_hash, str) or not SHA.fullmatch(expected_hash))):
            issue("invalid_hash")
        elif state == "completed" and expected_hash is None:
            issue("missing_hash")
        try:
            fd, info = open_relative(root_fd, output)
        except FileNotFoundError:
            if state == "completed":
                issue("missing_completed_output")
            elif not claimed and not row["issues"]:
                row["resume"] = "candidate"
        except (OSError, QueueError):
            issue("unsafe_or_unreadable_output")
        else:
            with os.fdopen(fd, "rb") as stream:
                if state != "completed":
                    issue("existing_unverified_output")
                elif info.st_size <= 0 or info.st_size > MAX_FILE:
                    issue("output_size_invalid")
                elif total + info.st_size > MAX_TOTAL:
                    issue("hash_budget_exceeded")
                else:
                    digest = hashlib.sha256()
                    remaining = info.st_size
                    while remaining:
                        chunk = stream.read(min(1024 * 1024, remaining))
                        if not chunk:
                            break
                        digest.update(chunk)
                        remaining -= len(chunk)
                    total += info.st_size
                    after = os.fstat(stream.fileno())
                    if remaining or stream.read(1) or (info.st_size, info.st_mtime_ns, info.st_ctime_ns) != (
                            after.st_size, after.st_mtime_ns, after.st_ctime_ns):
                        issue("output_changed_during_check")
                    elif digest.hexdigest() != expected_hash:
                        issue("hash_mismatch")
                    else:
                        row["local_verified"] = True
                        distinct(hashes, expected_hash, "duplicate_content")
        if claimed and not row["local_verified"]:
            issue("unverified_publication_claim")
    issues = any(row["issues"] for row in rows)
    for row in rows:
        if row["issues"]:
            row["local_verified"] = False
        if issues:
            row["resume"] = "hold"
    return {"queue_consistent": not issues, "jobs": rows, "state_counts": {
        state: sum(row.get("state") == state for row in rows)
        for state in ("pending", "failed", "completed")},
        "verified_completed": sum(row["local_verified"] for row in rows),
        "manual_review_required": True}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace")
    parser.add_argument("manifest")
    args = parser.parse_args(argv)
    try:
        root_fd = open_root(args.workspace)
        try:
            result = verify(root_fd, read_manifest(root_fd, args.manifest))
        finally:
            os.close(root_fd)
    except (OSError, QueueError, OverflowError):
        print(json.dumps({"input_error": "invalid_or_unreadable_workspace_or_manifest"}))
        return 2
    print(json.dumps(result, indent=2))
    return 0 if result["queue_consistent"] else 1


if __name__ == "__main__":
    sys.exit(main())
