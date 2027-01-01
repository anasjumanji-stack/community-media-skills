---
name: caption-cue-hold-after-speech-review
description: Compare explicit matched caption and manually reviewed speech-end timestamps per cue ID, flagging early departure or excessive/insufficient post-speech hold against chosen thresholds. Offline end-timing review, no extraction or synchronization verification.
---

# Review caption end hold

Use when a manual review established the speech end associated with each individual caption cue. Unlike speech-span coverage, this compares **matched per-ID ending timestamps** only, not intervals, speech extraction, cue starts, reading rate or full alignment. Specify which cue IDs are expected and choose the allowable early-departure tolerance and post-speech hold range before looking at outcomes.

```sh
python scripts/review.py < approved_caption_ends.json
```

```json
{"duration_ms":10000,"max_early_ms":100,"min_hold_ms":100,"max_hold_ms":900,
 "expected_cue_ids":["cue-1","cue-2"],
 "matches":[
  {"id":"cue-1","speech_end_ms":1500,"caption_end_ms":1700},
  {"id":"cue-2","speech_end_ms":4000,"caption_end_ms":3900}
 ]}
```

Times are integer milliseconds within the timeline; null means a timestamp could not be established. Each opaque cue ID appears at most once. Missing or unexpected matches and unknown timestamps require review, never presumed success. Calculate signed hold = caption end minus speech end. Values below zero are early departures, flagged only when their magnitude exceeds max_early_ms. For nonnegative holds, flag those strictly below min_hold_ms or strictly above max_hold_ms. Boundary equality is permitted, including the explicitly tolerated early-end range. Report all deltas, not just flagged ones. This checker does not prescribe a universal hold threshold.

The paired speech-end timestamp is a user/editor declaration, not proof of speech content; use actual playback to confirm accuracy, context, readability and whether a particular hold is justified. Do not automatically extend, trim or alter cues or audio. Never invent speech endpoints from caption timing.

Strict bounded stdin JSON max 1 MiB, 2,000 expected IDs and 2,000 candidate matches; stdout JSON only. No media, subtitle text, files, extraction model, network, editing or publishing. Exit 3 on review flags; 2 malformed input; 0 no declared flags.
