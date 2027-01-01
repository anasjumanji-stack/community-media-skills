---
name: local-png-sequence-manifest-review
description: Review an explicit PNG frame sequence manifest for missing or duplicate numeric indices, expected image dimensions, file size and hash declarations, and nominal frame-rate duration. Offline metadata review only; no image reads or render certification.
---

# Review a PNG sequence manifest

Use after producing a manifest from authorized render frames, before handoff to an encoder. Confirm the intended starting frame index, exact frame count, source dimensions, and rational frame rate from the project. Set the planned dimensions and count independently of the actual manifest so missing frames cannot shrink the expectation.

Supply numeric frame indices and metadata only (no paths, frame pixels, user data, or filenames). All SHA-256 values and file byte counts must be actual observations from an authorized local scan; the helper does not read or hash files itself.

```sh
python scripts/review.py < approved_frame_manifest.json
```

```json
{
  "start_index":1,"expected_frame_count":2,"width":720,"height":1280,
  "fps_num":24,"fps_den":1,
  "frames":[
    {"index":1,"width":720,"height":1280,"size_bytes":1000,
     "sha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"},
    {"index":2,"width":720,"height":1280,"size_bytes":1100,
     "sha256":"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"}
  ]
}
```

The hashes here are illustrative; use observed byte hashes in practice. The checker accepts exact schema, bounded integer indices and dimensions, positive bounded byte size and lowercase hex SHA-256. Missing expected indices, out-of-range indices, duplicate index declarations, dimension mismatch, and contradictory same-hash metadata are structural holds. Repeated identical hashes at distinct indices are reported as content-repeat review flags, not proof of unintended repetition: deliberate static frames or hold animation may be valid. Different hashes do not prove distinct visible images.

Nominal planned duration = expected frame count × fps_den/fps_num. A duration calculated from the unique listed expected indices describes only manifest coverage; gaps do not mean the encoded timeline should be collapsed. Report both rational and approximate seconds. The tool does not infer timing from index names, inspect pixels, confirm actual file contents, encode anything or certify motion, audio synchronization, frame-rate integrity or visual quality.

Use the output to investigate omissions and actual rendered frames; separately confirm full decode, intended frame count, actual playback and any authorized encoding steps. Strict stdin JSON max 1 MiB, at most 5,000 planned and 5,000 observed frame records, stdout JSON. No filesystem, network, rendering or publishing.
