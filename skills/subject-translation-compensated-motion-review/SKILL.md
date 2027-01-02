---
name: subject-translation-compensated-motion-review
description: Review explicitly supplied subject landmark or bounding-box center observations against consistent matched background anchors, subtracting image-plane translation to measure relative displacement. Use for conservative motion evidence, not automatic tracking or visual quality approval.
---

# Review subject-relative motion evidence

Provide manually verified or independently measured matching background landmarks and one subject point or bbox across frames of a single shot. Coordinates are pixels in an unchanged common image coordinate system. Anchors must refer to the same stationary background landmarks; they must not be on the moving subject. At least two well-separated anchors are required. This is not a tracker or image reader.

```json
{"width":320,"height":240,"subject_mode":"point","anchor_tolerance_px":0.5,"motion_threshold_px":3,"frames":[{"index":0,"time_ms":0,"subject":[100,80],"anchors":{"a":[20,20],"b":[220,160]}},{"index":12,"time_ms":500,"subject":[113,84],"anchors":{"a":[30,24],"b":[230,164]}}]}
```

```sh
python scripts/review.py < supplied-observations.json
```

Subject mode is "point" ([x,y]) or "bbox" ([left,top,right,bottom] with exclusive right/bottom; center only). Frame indices and timestamps increase strictly; sampled frames need not be consecutive. Declare the residual tolerance and meaningful displacement threshold explicitly in pixels. Frame and time values are supplied evidence, not verified playback timestamps.

Subtract each anchor's first-frame position, then take the coordinate-wise median translation per frame. If any anchor offset differs from this translation by more than tolerance (Euclidean distance), return UNKNOWN; do not discard inconvenient anchors. Missing subject, missing/mismatched anchors, or baseline anchor separation below max(2 px, 4× tolerance) also yields UNKNOWN. Use null subject/anchors for unavailable observations. Do not interpolate. Subtract median background translation from the subject's displacement relative to the first frame. Report maximum compensated displacement, sampled path length and per-frame residuals. The threshold labels evidence only, not approval. An object may deform in place or move between samples; a low score does not prove it is static.

Translation consistency alone cannot distinguish actual camera translation from moving anchors, coherent parallax, rotation/zoom that evade the test or inaccurate observations. It cannot detect body-part gesture from bbox center, assess meaning, prove actual 3D motion, guarantee editorial quality, or establish visual or clinical approval. Review original playback and samples independently. Use one shot only; do not apply across cuts.

Python stdlib, ≤256 KiB JSON, 2–240 frames, 2–16 anchors, max 8192 px dimensions. Exit 0 evidence computed even below threshold; exit 1 UNKNOWN; exit 2 invalid input. No image/video reads, edits or external calls.

```sh
python -B -m unittest discover -s scripts -p test_review.py -v
```
