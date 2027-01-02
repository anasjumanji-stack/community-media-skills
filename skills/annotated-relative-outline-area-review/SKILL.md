---
name: annotated-relative-outline-area-review
description: Compare reviewer-marked convex object and fixed-control outlines across one shot using exact projected polygon area ratios and explicit drift thresholds.
---

# Projected outline area review

Annotate the same fully visible intended rigid prop and a nearby fixed fully visible control across one continuous shot, using ordered strictly convex polygon vertices at native integer-pixel coordinates. Keep the same image canvas and comparable outlined surfaces. Input JSON width, height, min_area_px2, control_drift_bp, prop_drift_bp, frames. Each frame has index, time_ms, prop, control; outlines are ordered lists of 3–32 distinct [x,y] vertices, or null for missing, occluded or uncertain evidence. Do not infer hidden edges. No collinearity, self-intersections or points outside the canvas.

Minimum area and tolerances must be declared before review; 100 basis points = 1%. Exact doubled polygon area is computed using the shoelace identity. Compare control area with baseline and prop/control ratio with its baseline. A control change above its threshold, too-small outline, or missing evidence returns UNKNOWN for the whole sequence. Prop drift above its declared tolerance flags REVIEW_AREA_DRIFT; equality is within tolerance. Ratios are projected 2D areas, not physical size or volume. Pose, articulation, foreshortening, parallax, zoom, inconsistent markup or occlusion can mislead. A low score is not proof of physically correct animation. Review actual playback, camera and geometry independently.

No tracking, video decoding, external requests, file writes or visual/clinical approval. Python standard library; 256 KiB manifest, 2–120 ordered frames, 8192-pixel maximum axis. Exact rational arithmetic uses documented [Fraction](https://docs.python.org/3/library/fractions.html) and separately installed [Python runtime](https://docs.python.org/3/license.html); no vendored third-party code.

```sh
python scripts/review.py < annotations.json
python -B -m unittest discover -s scripts -v
```

Exit code 0 measured (including review flags), 1 UNKNOWN, 2 invalid input.
