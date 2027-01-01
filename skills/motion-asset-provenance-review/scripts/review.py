#!/usr/bin/env python3
"""Bounded exact-byte reuse review for declared creative-asset manifests."""
import argparse
import json
import re
import sys
from collections import defaultdict

MAX_BYTES = 1024 * 1024
MAX_ASSETS = 2000
MAX_VIDEOS = 500
MAX_SHOTS = 5000
MAX_REFS = 10000
ID = re.compile(r"[A-Za-z0-9_-]{1,64}", re.ASCII)
SHA = re.compile(r"[0-9a-f]{64}", re.ASCII)
KINDS = {"still", "model3d", "animation"}
ORIGINS = {"authored", "generated", "third-party", "unknown"}


class Invalid(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise Invalid(message)


def exact_keys(value, fields, location):
    require(type(value) is dict and set(value) == set(fields),
            f"{location}: unexpected or missing fields")


def list_bounded(value, high, location):
    require(type(value) is list and 1 <= len(value) <= high,
            f"{location}: expected nonempty bounded array")
    return value


def identifier(value, location):
    require(type(value) is str and ID.fullmatch(value) is not None,
            f"{location}: invalid opaque identifier")
    return value


def unique_key_pairs(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON object key")
        result[key] = value
    return result


def reject_constant(_value):
    raise Invalid("non-finite JSON constant")


def load(source):
    raw = source.read(MAX_BYTES + 1)
    require(len(raw) <= MAX_BYTES, "manifest exceeds byte limit")
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique_key_pairs,
                      parse_constant=reject_constant)


def review(manifest):
    exact_keys(manifest, ("version", "assets", "videos"), "manifest")
    require(type(manifest["version"]) is int and manifest["version"] == 1,
            "manifest: expected version 1")
    assets = {}
    hashes = defaultdict(list)
    for i, asset in enumerate(list_bounded(manifest["assets"], MAX_ASSETS, "assets")):
        loc = f"assets[{i}]"
        exact_keys(asset, ("id", "kind", "origin", "sha256", "recurring_character"), loc)
        aid = identifier(asset["id"], loc)
        require(aid not in assets, f"{loc}: duplicate asset id")
        kind, origin, digest, recurring = (asset[k] for k in
                                            ("kind", "origin", "sha256", "recurring_character"))
        require(type(kind) is str and kind in KINDS, f"{loc}: invalid asset kind")
        require(type(origin) is str and origin in ORIGINS, f"{loc}: invalid origin label")
        require(type(digest) is str and SHA.fullmatch(digest) is not None,
                f"{loc}: invalid sha256")
        require(type(recurring) is bool, f"{loc}: recurring_character must be boolean")
        require(not recurring or kind == "model3d",
                f"{loc}: recurring character exception only for model3d")
        assets[aid] = asset
        hashes[digest].append(aid)
    videos = set()
    usages = defaultdict(set)
    total_shots = total_refs = 0
    for i, video in enumerate(list_bounded(manifest["videos"], MAX_VIDEOS, "videos")):
        loc = f"videos[{i}]"
        exact_keys(video, ("id", "shots"), loc)
        vid = identifier(video["id"], loc)
        require(vid not in videos, f"{loc}: duplicate video id")
        videos.add(vid)
        shot_ids = set()
        for j, shot in enumerate(list_bounded(video["shots"], MAX_SHOTS, f"{loc}.shots")):
            sloc = f"{loc}.shots[{j}]"
            total_shots += 1
            require(total_shots <= MAX_SHOTS, "total shot limit exceeded")
            exact_keys(shot, ("id", "asset_ids"), sloc)
            sid = identifier(shot["id"], sloc)
            require(sid not in shot_ids, f"{sloc}: duplicate shot id in video")
            shot_ids.add(sid)
            refs = set()
            for ref in list_bounded(shot["asset_ids"], MAX_REFS, f"{sloc}.asset_ids"):
                total_refs += 1
                require(total_refs <= MAX_REFS, "total asset reference limit exceeded")
                aid = identifier(ref, sloc)
                require(aid not in refs, f"{sloc}: duplicate asset reference")
                require(aid in assets, f"{sloc}: unknown asset reference")
                refs.add(aid)
                usages[assets[aid]["sha256"]].add((vid, sid, aid))

    findings = []
    exemptions = []
    conflicts = []
    for digest, aliases in sorted(hashes.items()):
        declared = [assets[aid] for aid in aliases]
        declaration_set = {(a["kind"], a["origin"], a["recurring_character"])
                           for a in declared}
        conflict = len(declaration_set) > 1
        if conflict:
            conflicts.append({"sha256": digest, "asset_ids": sorted(aliases)})
        mappings = sorted(usages.get(digest, set()))
        video_ids = sorted({vid for vid, _, _ in mappings})
        if len(video_ids) < 2:
            continue
        entry = {"sha256": digest, "asset_ids": sorted(aliases),
                 "video_ids": video_ids,
                 "usages": [{"video_id": v, "shot_id": s, "asset_id": a}
                            for v, s, a in mappings],
                 "conflicting_declarations": conflict}
        if not conflict and all(a["kind"] == "model3d" and a["recurring_character"]
                                for a in declared):
            exemptions.append(entry)
        else:
            findings.append(entry)

    used_ids = {aid for mappings in usages.values() for _, _, aid in mappings}
    unknown = sorted(a["id"] for a in assets.values() if a["origin"] == "unknown")
    status = ("reuse_found" if findings else "review_needed" if conflicts or unknown
              else "no_declared_nonexempt_cross_video_reuse")
    return {
        "status": status,
        "counts": {"assets": len(assets), "videos": len(videos),
                   "shots": total_shots, "references": total_refs},
        "cross_video_reuse": findings,
        "recurring_model_exemptions": exemptions,
        "conflicting_declarations": conflicts,
        "unknown_origin_asset_ids": unknown,
        "unused_asset_ids": sorted(set(assets) - used_ids),
        "scope": "Declared manifest only; exact-byte SHA-256 matches; no asset, rights, "
                 "visual similarity, completeness, or motion quality verification."
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args(argv)
    try:
        report = review(load(sys.stdin.buffer))
    except (Invalid, OSError, UnicodeError, ValueError, RecursionError) as exc:
        # Avoid echoing filesystem paths, manifest strings, or parser-controlled text.
        message = str(exc) if isinstance(exc, Invalid) else "unreadable or malformed JSON"
        print(json.dumps({"status": "invalid_manifest", "error": message}))
        return 2
    print(json.dumps(report, indent=2, sort_keys=True))
    return 1 if (report["cross_video_reuse"] or report["conflicting_declarations"]
                 or report["unknown_origin_asset_ids"]) else 0


if __name__ == "__main__":
    sys.exit(main())
