---
name: subject-similarity-compensated-motion-review
description: Measure supplied subject motion after fitting uniform scale, rotation and translation from matched background landmarks, with geometric conditioning and residual gates.
---
# Similarity-compensated motion evidence

Supply stationary background landmark IDs and one subject point per sampled frame in the same shot. Use continuous pixel coordinates on a common canvas. At least three well-spread, non-collinear anchors are required in every frame. The largest triangle double area divided by maximum pair-distance squared must be at least 0.02. Fit an orientation-preserving similarity from baseline to each frame, reject a maximum anchor residual above the positive declared tolerance and scale outside 0.25–4. Inversely transform the subject into baseline coordinates and report maximum sampled displacement.

This is 2D evidence, not automatic tracking, camera calibration, perspective or affine correction, pose detection, or visual approval. Moving anchors, depth/parallax, inaccurate samples, unmodeled deformation, and between-sample events can mislead. Missing subject or landmarks, ID changes, poor conditioning and failed fitting return UNKNOWN; never silently discard landmarks.

Read JSON from stdin (at most 256 KiB). Required fields: width, height, tolerance_px (0.001–20), threshold_px (positive), frames (2–120). Every frame contains increasing integer index and time_ms, subject [x,y] or null, and anchors mapping 3–16 IDs to [x,y] or null. Canvas dimensions 2–8192. All coordinates within canvas.

```sh
python scripts/review.py < observations.json
python -B -m unittest discover -s scripts -v
```

Exit 0: evidence computed above or below threshold; 1: UNKNOWN; 2: malformed input. Human review is still required. Standard library only; no network or file writes.
