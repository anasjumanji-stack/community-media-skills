#!/usr/bin/env python3
"""Normalize explicit public GitHub repository links into a deduplicated queue."""
import argparse
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

MAX_BYTES = 2_000_000
MAX_LINKS = 20_000
OWNER = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})")
REPO = re.compile(r"[A-Za-z0-9_.-]{1,100}")
RESERVED = {"topics", "collections", "orgs", "users", "marketplace", "search", "settings", "login", "sponsors", "features", "about", "explore", "new"}

def identity(url):
    if not isinstance(url, str) or len(url) > 1024 or url.strip() != url or any(c.isspace() for c in url):
        return None
    try:
        parts = urlsplit(url)
        if parts.scheme.lower() != "https" or parts.netloc.lower() != "github.com":
            return None
    except ValueError:
        return None
    path = parts.path.strip("/").split("/")
    if len(path) < 2:
        return None
    owner, repo = path[:2]
    if repo.lower().endswith(".git"):
        repo = repo[:-4]
    if owner.lower() in RESERVED or not OWNER.fullmatch(owner) or not REPO.fullmatch(repo) or repo in (".", ".."):
        return None
    return owner.lower() + "/" + repo.lower()

def catalog(urls):
    if not isinstance(urls, list) or len(urls) > MAX_LINKS:
        raise ValueError("input must be a JSON array of bounded length")
    known = {}
    rejected = 0
    for u in urls:
        name = identity(u)
        if name is None:
            rejected += 1
            continue
        known[name] = known.get(name, 0) + 1
    return {"received":len(urls),"unique_candidates":len(known),
            "duplicate_links":sum(known.values())-len(known),"rejected":rejected,
            "candidates":[{"repository":"https://github.com/"+k,
                           "observations":v,"status":"official_review_required"} for k,v in sorted(known.items())]}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("input",type=Path)
    a=p.parse_args()
    try:
        f=a.input.expanduser().absolute()
        if any(x.is_symlink() for x in (f,*f.parents)) or not f.is_file() or f.stat().st_size>MAX_BYTES:
            raise ValueError("input must be an explicit regular local JSON file within size limit")
        result=catalog(json.loads(f.read_text(encoding="utf-8")))
    except (OSError, UnicodeError, ValueError):
        p.error("invalid local input or exceeded limits")
    print(json.dumps(result,indent=2,allow_nan=False))

if __name__=="__main__":
    main()
