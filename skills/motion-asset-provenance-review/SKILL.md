---
name: motion-asset-provenance-review
description: Review a local JSON asset manifest for exact still-image, 3D-model, or animation reuse across independent videos, including an explicit recurring-character-model exception. Use when reviewing asset lineage or shot-to-asset mapping before video delivery; not for visual similarity, copyright clearance, or motion-quality evaluation.
---

# Motion asset provenance review

Use the recorded asset and shot mapping to identify exact-byte reuse across distinct video IDs. Keep source and rights evidence separate from the manifest. Never describe a clean report as proof of originality, quality, ownership, or permission.

1. Use opaque IDs, not names, paths, URLs, or personal information. Calculate SHA-256 from the actual asset bytes using a trusted local hashing utility. Record the origin label only as a declaration, not an assessment of rights. Use `unknown` when origin is not established.
2. Map each shot to every creative asset used in it, including still images, 3D models, and animations. If the same bytes have multiple IDs, declare each ID explicitly and preserve their hashes. Do not use a digest of the final video instead of an asset digest.
3. Mark `recurring_character: true` **only** on a deliberately recurring 3D character model. The exception does not cover reused background art, stills, animation clips, or unrelated models.
4. Save the following bounded schema as UTF-8 JSON. The asset and video IDs, and shot IDs within each video, must be unique. IDs consist of 1–64 ASCII letters, digits, `_`, or `-`; hash format is 64 lowercase hex digits.

```json
{
  "version": 1,
  "assets": [
    {"id": "asset-a", "kind": "still", "origin": "authored",
     "sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
     "recurring_character": false},
    {"id": "model-b", "kind": "model3d", "origin": "generated",
     "sha256": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
     "recurring_character": true}
  ],
  "videos": [
    {"id": "video-1", "shots": [{"id": "shot-1", "asset_ids": ["asset-a", "model-b"]}]},
    {"id": "video-2", "shots": [{"id": "shot-1", "asset_ids": ["model-b"]}]}
  ]
}
```

The example hashes are synthetic; never use them as evidence. Allowed origins: `authored`, `generated`, `third-party`, `unknown`. Allowed kinds: `still`, `model3d`, `animation`.

Run the bundled helper using Python 3.9+ (standard library only):

```bash
python scripts/review.py < manifest.json
```

Exit 0 means no cross-video non-exempt exact-byte reuse, conflicting declaration, or unknown origin was found in the supplied manifest. Exit 1 means reuse was found or conflicting declarations/unknown origins require review; exit 2 means malformed, oversized, or unreadable input. These status codes evaluate only declared metadata. Reports are JSON. Review every reported hash and its mapped video/shot/asset IDs; investigate conflicting declarations and unknown origins separately. Reuse inside one video is not counted. Recurring-model groups are exempt only if **every** manifest declaration of those bytes identifies them as recurring 3D models and the kind/origin declarations are consistent.

The validator reads UTF-8 JSON only from standard input (maximum 1 MiB), accepts no file path argument, never opens a file or network connection, and enforces record and reference limits. Redirect only a manifest you intend to disclose to this local process. It cannot detect edits, perceptual similarity, incorrect hashes, omitted assets, or undeclared reuse; verify evidence and inspect actual source assets independently if needed.
