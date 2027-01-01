---
name: subtitle-cue-pause-review
description: Review long intervals of explicitly declared speech activity not covered by caption cue ranges. Offline interval-coverage check; does not detect speech, transcribe, or validate actual timing or language.
---

# Review uncovered speech intervals

Use when reviewed speech-activity intervals are already available and you need to find long stretches that may have no captions. This does not extract speech from sound, infer activity from silence, or inspect subtitle text. Supply only explicit reviewed timing intervals for one caption track, no audio, file paths or words. Choose the minimum uncovered duration for follow-up; breaths, pauses and deliberate uncaptioned content may be legitimate.

```sh
python scripts/review.py < approved_speech_caption_ranges.json
```

```json
{"duration_ms":9000,"min_uncovered_review_ms":500,
 "speech_spans":[{"start_ms":1000,"end_ms":3000},{"start_ms":5000,"end_ms":8000}],
 "caption_cues":[{"start_ms":1100,"end_ms":1500},{"start_ms":2500,"end_ms":3000},
                 {"start_ms":5200,"end_ms":7900}]}
```

All intervals use half-open integer milliseconds within the timeline. Each list must be sorted by nondecreasing start. Overlapping/touching speech spans merge; caption cues are likewise merged to avoid double counting. Subtract the union of caption intervals from the union of speech spans. Each uncovered contiguous interval at least the selected threshold is flagged; gaps in actual declared speech activity do not count, and a caption extending into silence is not a failure of this check. Report total speech, covered and uncovered milliseconds even when uncovered intervals fall below the threshold. If no speech intervals were provided, report no speech evidence rather than a completeness pass.

This is interval evidence only. Check the actual audio, subtitle language/content and intended accessibility requirements before deciding whether an interval needs a caption or should remain silent. Never fabricate coverage, automatically add text, or trim speech just to change this score.

Bounded stdin JSON (1 MiB, 2,000 speech spans and 2,000 cues), stdout JSON only, no media access, network, writes or publication. Exit 3 indicates a long uncovered speech interval or missing speech evidence, 2 invalid input, 0 no declared review flag.
