---
name: local-srt-cut-map-conform
description: Conform existing authorized SRT captions to an explicit multi-cut keep-range edit map using exact millisecond arithmetic, verified retained cue text, explicit boundary handling, and review counts. Use after a known hard-cut edit removes source intervals, not to infer synchronization.
---

# Conform captions after explicit hard cuts

Provide an existing reviewed SRT string and an explicit source-time edit map in one UTF-8 JSON object on stdin. The source keep ranges are ordered, mutually nonoverlapping, half-open [start, end) integer milliseconds. Their retained media is assumed to concatenate immediately, with the first retained range starting at output time zero. Ranges may be adjacent; combining them first is appropriate if there is no intended shot boundary. No media is read or changed. The user must establish that this map describes the actual hard-cut edit.

Example input:
```json
{"srt":"1\n00:00:01,000 --> 00:00:02,000\nA reviewed cue.\n\n2\n00:00:05,000 --> 00:00:06,000\nAnother cue.\n","keep":[[0,3000],[5000,7000]],"partial":"reject"}
```
The second cue becomes 00:00:03,000 to 00:00:04,000. Total destination duration is 5000 ms.

Choose partial handling explicitly. With "reject", an intersecting cue not fully contained in one retained range causes refusal; wholly removed cues are omitted. With "clip", preserve the original full text for each positive-duration intersection; a cue crossing multiple retained ranges is split into multiple output cues with identical payload. This can display words no longer spoken or repeat text, so review all boundary cues during playback. Exact touching endpoints are not positive intersections. Output cues are sorted by destination start with stable tie order and renumbered consecutively; existing overlaps are allowed. Text payload and markup are unchanged, apart from CRLF normalization.

```sh
(set -C; python scripts/conform.py < approved-edit-map.json > new-cut-captions.srt)
```
Use an explicitly new output path. The script emits a verified SRT on stdout and a JSON count receipt on stderr (including dropped, boundary and split cues). Invalid input or empty retained set returns exit 2 and no SRT bytes; shell redirection may create an empty file.

Strict subset: canonical numeric cue IDs, canonical SRT millisecond timing, nondecreasing starts, nonempty text, UTF-8 optional SRT BOM, 5,000 cues/pieces, 100 ranges, 2 MiB input/output, maximum two-digit-hour timestamp. Stdlib only. No audio/video analysis, language changes, time stretching, crossfade modeling, inferred synchronization or publication. Always inspect the resulting captions against the final edited media.

```sh
python -B -m unittest discover -s scripts -p test_conform.py -v
```
