---
name: annotated-projected-contact-sustain-review
description: Measure manually marked hand-to-object projected point gaps and sampled proximity coverage across ordered native frame observations with explicit unknown visibility.
---

# Review sampled projected contact proximity

Choose one intended hand/prop contact event and required time span within one shot. Independently inspect actual native frames and mark the same intended hand contact point and corresponding surface point on the same prop. Mark evidence visibility visible, occluded, or uncertain; nonvisible samples must have null points. Never infer hidden coordinates.

Manifest JSON: width, height, required_span_ms, max_gap_px, max_sample_gap_ms, frames. Span is inclusive [start,end]. Frame rows: index, time_ms, visibility, hand_point, object_point, with integer native pixel [x,y]. Indices and times strictly increase within span; endpoint samples exactly at both boundaries and intervals within the declared sample-gap limit are required for complete sampled coverage. Missing boundaries, occlusion, uncertainty, and excessive intervals make evidence incomplete.

Compute exact squared Euclidean point gaps and compare to the squared threshold; report distances in pixels. Longest qualifying sampled-run span is measured across consecutive available qualifying samples with acceptable gaps, breaking on outside tolerance, missing evidence or large time gap. It is not proven continuous contact duration. An observed spatial gap yields REVIEW_PROJECTED_GAP even if coverage is incomplete; otherwise UNKNOWN when incomplete, or SAMPLED_PROXIMITY_WITHIN_TOLERANCE when complete. Perspective, occlusion, scale, mismatched markers and between-sample movements can mislead. This is not contact detection, force/3D contact proof, or visual/clinical approval. Inspect actual playback and object geometry separately.

Python standard library, ≤256 KiB, 2–240 frames, 8192px maximum canvas axis. No media reads, writes, network, edits or upload. Independently implemented arithmetic using [Python math](https://docs.python.org/3/library/math.html), separately installed [Python runtime license](https://docs.python.org/3/license.html), no copied external code.

```sh
python scripts/review.py < approved-contact-observations.json
python -B -m unittest discover -s scripts -v
```

Exit 0 measured including review flags, 1 UNKNOWN, 2 invalid input.
