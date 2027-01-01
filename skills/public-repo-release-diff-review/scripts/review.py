"""Compare explicit text-file manifests without reading files or repository."""
import json
import re
import sys

MAX_INPUT = 1_048_576
MAX_ENTRIES = 2000
MAX_FILE = 16 * 1024 * 1024
ROOT_EXACT_ALLOWED = {".gitignore", ".gitattributes", "skills_catalog.json"}
TEXT_EXTS = {".md", ".txt", ".py", ".js", ".ts", ".tsx", ".jsx", ".css", ".html",
             ".rs", ".go", ".java", ".c", ".cpp", ".h", ".hpp", ".rb", ".sh"}
GENERIC_NO_EXT = {"LICENSE", "NOTICE", "COPYING", "README"}
SENSITIVE_WORDS = {"secret", "secrets", "credential", "credentials", "private", "internal",
                   "password", "passwords", "token", "tokens", "config", "configuration",
                   "settings", "key", "keys", "backup", "backups", "personal", "customer",
                   "customers", "client", "clients", "wallet", "account", "accounts", "auth",
                   "cert", "certs", "env", "invoice", "invoices", "log", "logs"}


def unique_keys(items):
    out = {}
    for k, v in items:
        if k in out:
            raise ValueError("duplicate JSON key")
        out[k] = v
    return out


def exact(obj, fields):
    if not isinstance(obj, dict) or set(obj) != fields:
        raise ValueError("unexpected or missing fields")


def pathname(value):
    if not isinstance(value, str) or not 1 <= len(value) <= 240:
        raise ValueError("invalid path")
    if value in ROOT_EXACT_ALLOWED:
        return value
    if not re.fullmatch(r"[A-Za-z0-9_./-]+", value) or value.startswith("/"):
        raise ValueError("nonrelative or ambiguous path")
    parts = value.split("/")
    for part in parts:
        if not part or part.startswith(".") or part.endswith(".") or ".." in part:
            raise ValueError("hidden, empty or ambiguous path component")
        words = re.split(r"[-_.]+", part.casefold())
        if any(w in SENSITIVE_WORDS for w in words):
            raise ValueError("potentially private or configuration path")
        if re.fullmatch(r"(?:con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\..*)?", part.casefold()):
            raise ValueError("reserved path component")
    leaf = parts[-1]
    ext = "." + leaf.rsplit(".", 1)[-1].lower() if "." in leaf else ""
    if ext not in TEXT_EXTS and leaf not in GENERIC_NO_EXT:
        raise ValueError("outside generic text path allowlist")
    return value


def file_value(obj):
    exact(obj, {"sha256", "size"})
    sha, size = obj["sha256"], obj["size"]
    if not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{64}", sha):
        raise ValueError("invalid SHA-256")
    if type(size) is not int or not 0 <= size <= MAX_FILE:
        raise ValueError("invalid file size")
    return dict(sha256=sha, size=size)


def register(path, registry):
    files, dirs = registry
    folded = path.casefold()
    if folded in files and files[folded] != path:
        raise ValueError("case-colliding paths")
    if folded in dirs:
        raise ValueError("file-directory path collision")
    parts = path.split("/")
    for i in range(1, len(parts)):
        prefix = "/".join(parts[:i])
        f = prefix.casefold()
        if f in files:
            raise ValueError("file-directory path collision")
        if f in dirs and dirs[f] != prefix:
            raise ValueError("case-colliding directories")
        dirs[f] = prefix
    files[folded] = path


def read_manifest(rows, case_paths):
    if not isinstance(rows, list) or len(rows) > MAX_ENTRIES:
        raise ValueError("invalid list size")
    result = {}
    for row in rows:
        exact(row, {"path", "sha256", "size"})
        path = pathname(row["path"])
        register(path, case_paths)
        if path in result:
            raise ValueError("duplicate path")
        result[path] = file_value({k: row[k] for k in ("sha256", "size")})
    return result


def read_expected(rows, case_paths):
    if not isinstance(rows, list) or len(rows) > MAX_ENTRIES:
        raise ValueError("invalid expectation list")
    result = {}
    for row in rows:
        exact(row, {"path", "before", "after"})
        path = pathname(row["path"])
        register(path, case_paths)
        if path in result:
            raise ValueError("duplicate expected path")
        before, after = (None if row[k] is None else file_value(row[k]) for k in ("before", "after"))
        if before == after:
            raise ValueError("declared change is a no-op")
        result[path] = dict(before=before, after=after)
    return result


def evaluate(data):
    exact(data, {"baseline", "candidate", "expected_changes"})
    case_paths = ({}, {})
    baseline = read_manifest(data["baseline"], case_paths)
    candidate = read_manifest(data["candidate"], case_paths)
    expected = read_expected(data["expected_changes"], case_paths)
    changes = []
    for path in sorted(set(baseline) | set(candidate) | set(expected)):
        before, after = baseline.get(path), candidate.get(path)
        if before == after and path not in expected:
            continue
        action = "unchanged" if before == after else ("added" if before is None else ("removed" if after is None else "modified"))
        actual = dict(before=before, after=after)
        if path not in expected:
            verdict = "unexpected_change"
        elif before == after:
            verdict = "expected_change_not_present"
        elif expected[path] != actual:
            verdict = "expected_hash_or_size_mismatch"
        else:
            verdict = "expected_change_matches"
        changes.append({"path": path, "action": action, **actual, "verdict": verdict})
    mismatches = sum(c["verdict"] != "expected_change_matches" for c in changes)
    return {
        "baseline_count": len(baseline), "candidate_count": len(candidate),
        "actual_added": sum(r["action"] == "added" for r in changes),
        "actual_modified": sum(r["action"] == "modified" for r in changes),
        "actual_removed": sum(r["action"] == "removed" for r in changes),
        "mismatch_count": mismatches, "exact_manifest_match": mismatches == 0,
        "changes": changes,
        "file_bytes_verified": False, "secret_scan_completed": False,
        "publication_authorized": False,
    }


def parse(raw):
    if len(raw) > MAX_INPUT:
        raise ValueError("input exceeds limit")
    try:
        return evaluate(json.loads(raw, object_pairs_hook=unique_keys))
    except (RecursionError, OverflowError):
        raise ValueError("invalid input") from None


def main():
    try:
        result = parse(sys.stdin.buffer.read(MAX_INPUT + 1))
    except (ValueError, UnicodeError):
        print("Invalid release manifest; verify scope, exact fields, paths, hashes and sizes.", file=sys.stderr)
        return 2
    print(json.dumps(result, allow_nan=False, indent=2))
    return 3 if result["mismatch_count"] else 0


if __name__ == "__main__":
    sys.exit(main())
