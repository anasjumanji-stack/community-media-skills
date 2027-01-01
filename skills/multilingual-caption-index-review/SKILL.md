---
name: multilingual-caption-index-review
description: Review multilingual caption cue-ID coverage and order against an explicit reference index, including declared per-cue translation-review status. Offline manifest review only; no timing, language or translation verification.
---

# Review multilingual cue index completeness

Use when separate translated caption tracks should preserve a reference cue-ID sequence. Give each source cue a stable opaque ID and export only the ordered ID sequence, not subtitle text, timestamps, audio, filenames or account data. The target tracks must be scoped to the same cue segmentation. If a language genuinely needs different segmentation, review its explicit mapping separately; do not force a false one-to-one alignment.

```sh
python scripts/review.py < approved_caption_index.json
```

```json
{"reference_language":"en","reference_cue_ids":["c1","c2","c3"],
 "tracks":[{"language":"ru","cues":[
   {"id":"c1","review_status":"reviewed"},{"id":"c2","review_status":"pending"},
   {"id":"c3","review_status":"unknown"}]},
  {"language":"zh-Hans","cues":[{"id":"c1","review_status":"reviewed"}]}]}
```

Each explicitly reviewed target track declares per-cue status reviewed, pending, unknown or rejected. A reviewed label is the submitter's assertion; this tool cannot confirm that a linguistic review was actually performed or assess translation quality. Missing cues are not silently treated as reviewed. It flags missing/extra/duplicate IDs, cue-order drift relative to the reference (ignoring unknown extra IDs for that check), and each declared non-reviewed status. Exact index presence and order plus declared review status only describe manifest completeness.

Language labels are concise distinct case-insensitive tags, separate from the reference. The checker neither knows whether a tag is officially registered nor validates translation language. Zero cue records in a target track are accepted as missing coverage; a completely absent target track is outside this explicit manifest, so verify the required track list separately before running. Do not manufacture cue IDs/statuses or automatically reorder a translation based only on flags.

Strict JSON stdin max 1 MiB, 2,000 reference IDs and 20 tracks, max 2,000 cues per track and 5,000 total target cues. JSON stdout only; no content, media reads, external translation, network, edits or publication. Exit 3 denotes a review flag, 2 malformed input, 0 exact declared coverage/order and reviewed statuses.
