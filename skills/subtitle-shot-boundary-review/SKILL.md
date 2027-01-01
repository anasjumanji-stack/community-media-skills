---
name: subtitle-shot-boundary-review
description: Review explicit subtitle cue timestamps against declared intentional shot boundaries, flagging unwanted cue crossings and near-boundary changes. Offline editorial alignment check, no language or media inspection.
---

# Review subtitles at shot changes

Use when subtitle persistence or text changes at picture cuts might confuse a visual reveal. This is not a subtitle-format validator, reading-rate review, or a transcription check. Choose the intended shot-boundary policy for each cut with the editor: optionally allow a cue to persist across it, especially where dialogue continues. Supply a numeric guard window on either side of the cut for cue edge changes to review.

```sh
python scripts/review.py < approved_boundary_plan.json
```

```json
{"duration_ms":10000,"boundaries":[
  {"index":1,"time_ms":3000,"allow_crossing":false,"guard_ms":150},
  {"index":2,"time_ms":6000,"allow_crossing":true,"guard_ms":100}
],"cues":[
  {"index":1,"start_ms":2200,"end_ms":3400},
  {"index":2,"start_ms":5900,"end_ms":6300}
]}
```

Times are integer milliseconds. Boundary indices are contiguous one-based in strictly increasing timestamp order, inside the timeline. Cue indices are one-based ordered by nondecreasing start time; intervals are half-open. A cue crosses a boundary only when its start is strictly before and its end strictly after the cut; exactly abutting the cut is not a crossing. Crossing an explicitly allowed cut is recorded but not flagged. Cue starts or ends within each boundary's guard, inclusive of threshold but excluding an exact cut alignment, are review flags. These are contextual edit decisions, not automatic retiming instructions.

The script handles one declared caption track; compare actual cut context and visual reveals before adjusting timing. It does not check dialogue synchronization, language, caption accuracy, frame content or viewer comprehension. It uses only bounded explicit stdin JSON (1 MiB, up to 500 boundaries, 2,000 cues) and outputs JSON to stdout. Counts are complete; per-boundary crossing and guard-edge details are each capped at the first 50 in input order, with omitted counts. No network, file reads, editing, or publishing. Exit 3 indicates a review flag, 2 malformed input, 0 no declared flags.
