---
name: caption-gap-classification-review
description: Check that manually reviewed classification intervals completely partition caption-free timeline gaps using explicit speech, intended-pause, transition or unknown labels. Offline annotation review, not automatic speech detection or text verification.
---

# Review manually classified caption gaps

Use when an editor has already reviewed caption-free intervals and marked their meaning. Unlike speech-coverage analysis, this requires a **complete partition of the caption-free timeline** and explicit review declarations. Do not infer speech, intentional pauses or transitions from timing alone. Supply numeric intervals and neutral tags only, no audio, clip names, dialogue or private text.

```sh
python scripts/review.py < approved_gap_classifications.json
```

```json
{"duration_ms":7000,
 "caption_cues":[{"start_ms":1000,"end_ms":3000},{"start_ms":4500,"end_ms":6500}],
 "classifications":[
   {"start_ms":0,"end_ms":1000,"tag":"transition","review_status":"reviewed"},
   {"start_ms":3000,"end_ms":4000,"tag":"intended_pause","review_status":"reviewed"},
   {"start_ms":4000,"end_ms":4500,"tag":"speech","review_status":"reviewed"},
   {"start_ms":6500,"end_ms":7000,"tag":"transition","review_status":"reviewed"}
 ]}
```

All intervals are half-open integer ms within the full timeline. Lists are sorted by nondecreasing start. Caption cues may overlap; their union determines the gaps (including leading/trailing gaps). Classifications may subdivide gaps, but must not overlap one another or extend into caption-occupied intervals. Every caption-free instant must receive exactly one classification. The sweep reports missing and overlapping classification intervals, and annotations applied while captions exist. A complete partition is separate from satisfactory editorial review.

Tag must be speech, intended_pause, transition or unknown; review_status must be reviewed, pending, or unknown. Any unknown tag or non-reviewed status remains a follow-up. A reviewed speech tag is a potential uncaptioned-speech issue and must be checked against the actual audio, language and accessibility requirement; no automatic caption addition. A reviewed intended_pause/transition is a declaration, not a factual finding by this tool.

Use strict bounded JSON stdin (1 MiB, 2,000 cue ranges and 2,000 classification ranges), JSON stdout. No audio detection, caption content, media files, network, editing or publishing. Exit 3 on incomplete or questionable declarations, 2 malformed input, 0 no declared review flags. Actual evidence, meaning, timing and final video remain unverified.
