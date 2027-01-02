---
name: annotated-action-beat-evidence-review
description: Compare explicitly annotated uncertainty brackets for observed action beats against approved shot-level timing windows. Use after actual visual inspection to distinguish inside, outside and unresolved timing evidence without assuming exact event time or certifying visual quality.
---

# Review sampled action-beat timing evidence

Before review, obtain the approved shot and action-beat windows (for example, reach begins, prop contact, reveal, or release). Inspect actual playback and independently bracket each identifiable event between the earliest and latest possible millisecond times supported by the available frames. Do not manufacture evidence from a planned animation key. This helper never reads video or detects actions.

```json
{"shots":[{"id":"shot1","span_ms":[0,4000],"beats":[{"id":"contact","window_ms":[1000,1300]},{"id":"release","window_ms":[2500,2800]}]}],"observed":[{"shot_id":"shot1","beat_id":"contact","bracket_ms":[1100,1150]},{"shot_id":"shot1","beat_id":"release","bracket_ms":[2450,2550]}]}
```

```sh
python scripts/review.py < approved-plan-and-observations.json
```

All times are supplied integer milliseconds on the same media timeline. Shot spans use inclusive start/exclusive end. Timing windows and observation brackets are inclusive on both endpoints. The declared plan must have ordered nonoverlapping shot spans and strictly separated action-beat windows within each shot. IDs are explicit and unique per applicable scope; observation IDs must exactly match a planned beat. Omit an unavailable observation or supply null instead of guessing.

WITHIN_WINDOW requires the entire observed bracket to fit in the timing window. OUTSIDE_WINDOW means the entire bracket is disjoint from the window, provided the entire bracket sits inside the shot. Brackets crossing shot boundaries, straddling a window boundary or missing evidence return UNKNOWN; the tool will not infer an event time. Overall status is REVIEW_REQUIRED if any outside result, UNKNOWN otherwise if evidence is incomplete, or ALL_BRACKETS_WITHIN_WINDOWS strictly for matching brackets. This is not evidence that the action actually happened, that it was meaningful, that playback or exact event timing is correct, that the story is effective or that visual/clinical approval has been granted. Review actual source frames, false/ambiguous observations and final motion separately. Never approximate absent evidence.

Bounded stdlib only: ≤256 KiB JSON, up to 100 shots and 500 total beats/observations. Exit 0 all supplied brackets within windows; exit 1 unresolved/outside evidence; exit 2 invalid structure. No files, video analysis, network, publishing or external tools.

```sh
python -B -m unittest discover -s scripts -p test_review.py -v
```
