---
name: subtitle-track-duration-edge-review
description: Review explicit first and last caption timing against an allowed display window and selected lead/tail gap limits. Offline track-edge check, not full subtitle structure, playback or language review.
---

# Review subtitle track edges

Use when a track's actual first-cue start and last-cue end were already obtained from a verified local subtitle/metadata review. Supply only those numeric endpoints, cue count, and the independently authorized display window. This tool is not a whole-track SRT validator and does not check internal cue timing, content, speech or playback.

```sh
python scripts/review.py < approved_track_edges.json
```

```json
{"duration_ms":10000,
 "allowed_window":{"start_ms":1000,"end_ms":9000},
 "max_leading_gap_ms":500,"max_trailing_gap_ms":1000,
 "tracks":[{"id":"track-a","cue_count":12,"first_start_ms":1250,"last_end_ms":8300}]}
```

All times are integer ms within the media duration. The allowed display window must have positive duration and be independently chosen for the project (for example, intentionally exclude opening or closing shots). A track starting before or ending after the allowed window is flagged. For edges within the window, leading gap = first start minus allowed start, trailing gap = allowed end minus last end. Flag strictly greater gaps than the supplied limits. Equality with window boundaries or limits is permitted. If first or last endpoint is unknown, it remains null and is flagged; zero cue count is explicitly empty, not success. A track with inconsistent endpoints or reversed/zero-length edge span is flagged.

These are endpoint assertions from a supplied snapshot only; they do not establish caption gaps inside a track, reading time, synchronization, correct text, intent, actual rendered duration or quality. Verify the real track/media if necessary, and never automatically lengthen or move captions based on these numeric flags.

Strict stdin JSON max 64 KiB, 200 tracks, bounded integer duration up to 24 hours and cue count 0–100,000. JSON stdout only; no subtitle file reads, media processing, network, edits or publication. Exit 3 review flags, 2 invalid schema, 0 no declared endpoint flags.
