#!/usr/bin/env python3
"""Read-only, conservative scanner for a deliberately staged public release."""
from pathlib import Path
import argparse
import json
import re
import sys

ALLOWED = {".md", ".py", ".json", ".csv", ".txt", ".yaml", ".yml", ".toml"}
MAX_FILE_BYTES = 200_000
MAX_FILES = 500
PATTERNS = {
    "private key": re.compile(r"-----BEGIN (?:[A-Z]+ )*PRIVATE KEY-----"),
    "GitHub credential": re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{25,}|github_pat_[A-Za-z0-9_]{25,})\b"),
    "API credential": re.compile(r"\b(?:sk-[A-Za-z0-9_-]{22,}|AKIA[A-Z0-9]{16}|AIza[A-Za-z0-9_-]{30,})\b"),
    "credential assignment": re.compile(r"(?im)^\s*(?:PASSWORD|API_KEY|ACCESS_TOKEN|CLIENT_SECRET|REFRESH_TOKEN|SECRET_KEY)\s*[:=]\s*['\"]?[A-Za-z0-9_./+\-=]{16,}"),
    "local absolute path": re.compile(r"(?i)(?<![A-Za-z])(?:/workspace/(?:scratch|shared)/[a-z0-9_-]+|/home/[a-z0-9_-]+/|[A-Z]:\\Users\\[a-z0-9_-]+)"),
    "email address": re.compile(r"(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b"),
}
EXAMPLE_ADDRESSES = {"user@example.com", "contact@example.com"}

def inspect(root: Path) -> dict:
    root = root.expanduser()
    if root.is_symlink() or not root.is_dir():
        return {"ok": False, "files": 0, "findings": [{"path": ".", "rule": "root must be a real directory"}]}
    findings = []
    files = 0
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root)
        label = rel.as_posix()
        if p.is_symlink():
            findings.append({"path": label, "rule": "symlink"})
            continue
        if label != ".gitignore" and any(part.startswith(".") or part == "__pycache__" for part in rel.parts):
            findings.append({"path": label, "rule": "hidden or cached entry"})
            continue
        if p.is_dir():
            continue
        files += 1
        if files > MAX_FILES:
            findings.append({"path": ".", "rule": "too many files; inspect smaller batches"})
            break
        if not p.is_file() or (label != ".gitignore" and p.suffix.lower() not in ALLOWED):
            findings.append({"path": label, "rule": "unexpected file kind"})
            continue
        if p.stat().st_size > MAX_FILE_BYTES:
            findings.append({"path": label, "rule": "file exceeds review limit"})
            continue
        try:
            data = p.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            findings.append({"path": label, "rule": "not readable UTF-8 text"})
            continue
        if "\0" in data:
            findings.append({"path": label, "rule": "binary NUL"})
            continue
        for rule, pattern in PATTERNS.items():
            matches = pattern.finditer(data)
            if any(rule != "email address" or m.group(0).lower() not in EXAMPLE_ADDRESSES for m in matches):
                findings.append({"path": label, "rule": rule})
    if not files:
        findings.append({"path": ".", "rule": "empty staging directory"})
    return {"ok": not findings, "files": files, "findings": findings}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    report = inspect(args.root)
    print(json.dumps(report, indent=2))
    return 0 if report["ok"] else 1

if __name__ == "__main__":
    sys.exit(main())
