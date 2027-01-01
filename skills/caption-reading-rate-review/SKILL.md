---
name: caption-reading-rate-review
description: Review pre-render caption design rates, exposure durations and cue collisions using explicit numeric cues and language-specific thresholds. Does not inspect caption text or validate translation accuracy.
---

# Review caption reading load

Use when designing captions before rendering a video, not when converting or correcting an SRT file. Supply only cue IDs, start/end times, language labels and counts. Do not send the text. Determine actual rendered glyph/grapheme or word counts using a consistent documented counting method for each language; Arabic and CJK should not inherit English word-rate assumptions. Limit thresholds are project-specific values chosen by the user or justified from a relevant style guide. This helper deliberately has no universal default.

Run the stdlib-only offline checker with explicit JSON:

```sh
python scripts/review.py < approved_caption_metrics.json
```

```json
{
  "duration_ms": 12000,
  "languages": {
    "en": {"count_unit":"word","max_per_second":3,"min_exposure_ms":1000,"min_gap_ms":80},
    "zh-Hans": {"count_unit":"glyph","max_per_second":8,"min_exposure_ms":1200,"min_gap_ms":80}
  },
  "cues": [
    {"id":"en-1","language":"en","start_ms":0,"end_ms":2000,"count":5},
    {"id":"zh-1","language":"zh-Hans","start_ms":0,"end_ms":2000,"count":10}
  ]
}
```

All cues must be ordered by non-decreasing start time (equal starts allowed), with positive exposure, count and bounded integer millisecond timestamps within the media duration. Declare explicit thresholds for each used language. Distinguish word counts from actual glyph counts; this tool cannot infer or confirm counts. Each language is treated as a separate alternate track, so different-language intervals do not collide. If subtitles will appear together on-screen, visually review their combined text and layout; do not use separate-track results as proof of no overlap.

Results flag same-language overlapping intervals, overly short gaps between consecutive visible intervals, exposures below the requested minimum and counts per second above the requested maximum. Exposure/rate/gap warnings are design proxies, not proof that a person can read comfortably. An actual visual pass must check screen safe areas, fonts, contrast, line breaks, motion, subtitle occlusion and combined text; linguistic accuracy and audio synchronization need separate review. Do not automatically shorten, retime or translate cues based on numerical flags.

The script accepts at most 1 MiB of JSON and 2,000 cues, reads stdin and writes stdout only, with no content, media, account or network access. A structural error or a flagged cue yields a nonzero exit code; a valid unflagged result does not certify a caption or render.
