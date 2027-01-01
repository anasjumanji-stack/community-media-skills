---
name: character-framing-review
description: Check declared pre-render subject framing for animation storyboards and shot plans, flagging cropped intended full-body subjects and explicitly declared action occlusion. Use with projected pixel rectangles and visibility estimates; not for measuring rendered frames or detecting objects in images.
---

# Character framing review

Before expensive rendering, ask the scene planner or projection pipeline for its estimated projected rectangle and the fraction of the intended action hidden by objects. Review important story beats separately; projections can change over time.

Use `scripts/review_framing.py` with JSON on stdin. It returns JSON flags per declared subject, from the supplied metadata only. The tool cannot inspect media, estimate occlusion, prove a natural gesture, identify characters, or certify final quality.

## Input

- The root has a `canvas` object with integer `width` and `height` in pixels (1–16384), and a nonempty `shots` array.
- Use short opaque nonpersonal IDs, matching ASCII `[A-Za-z0-9_-]{1,80}`. Each shot has a unique `id` and a nonempty `subjects` array of up to 32 records. Each subject has a unique `id` within the shot, a `bbox` of four pixel coordinates `[left, top, right, bottom]`, and `action_occlusion` explicitly supplied as a fraction in [0,1] or null if unknown. Coordinates are from the top-left; widths/heights must be positive. Rectangles may extend outside the canvas.
- Optional `intent` is `full-body` (default) or `close-up`. A close-up intentionally crops the subject and should not be flagged merely for that, but an entirely out-of-frame subject or obstructed action remains a concern.
- Optional root `safe_margin` is an integer inset in pixels (default 0) and `occlusion_threshold` is the fraction at or above which explicitly reported action occlusion is flagged (default 0.25). A full-body rectangle outside the inset but within the canvas is flagged as a framing-margin risk, not reported as cropped.

Example:

```bash
printf '%s' '{"canvas":{"width":720,"height":1280},"safe_margin":24,"shots":[{"id":"walk-start","subjects":[{"id":"walker","intent":"full-body","bbox":[-5,200,300,1250],"action_occlusion":0.35}]}]}' | python3 scripts/review_framing.py
```

Exit status is 0 when no subjects are flagged, 1 for one or more flagged subjects (JSON still emitted to stdout), and 2 for invalid metadata (fixed generic error on stderr only). Duplicate JSON keys and nonfinite values are invalid.

Interpret `visible_rectangle_fraction` as the computed proportion of the supplied rectangular area inside the canvas, **not** measured character visibility. `action_occlusion` is not inferred from intersections with other rectangles; foreground depth and intended movement are not known.

For a warning, revise the camera, blocking, foreground depth or prop placement. Maintain intentionally close action studies when the key action remains legible. Unknown occlusion requires review, not a zero estimate. Review the actual rendered opening, representative action frames and cut boundaries before making final quality claims. Preserve deliberate creative framing when it serves the story. No publishing, media mutation or access to external services follows from this review.
