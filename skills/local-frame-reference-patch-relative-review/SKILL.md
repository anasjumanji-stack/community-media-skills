---
name: local-frame-reference-patch-relative-review
description: Compare mean decoded RGB of a known reference patch in two explicitly authorized distinct local MP4s at selected matched frame times and a shared normalized ROI; report candidate color differences without calibration or identity claims.
---

# Local frame reference patch relative review

Require an expressly authorized local root, two distinct relative MP4s (reference master and candidate), 1–10 explicit pairs of reference/candidate timestamps, a shared normalized ROI [left, top, right, bottom] that the editor confirms contains the corresponding known reference patch, maximum Euclidean mean RGB distance (0 to sqrt(3×255²)).

```sh
python scripts/review.py --root /authorized/local --reference master.mp4 --candidate export.mp4 --pair 1.2 1.3 --pair 4 4.1 --roi 0.1 0.2 0.3 0.4 --max-delta 20
```

Existing Python 3, FFmpeg, FFprobe, Pillow. Decode actual frames with default autorotation; inward-round normalized ROI separately on each raster, minimum 2×2 pixels; report both actual geometries and pixel populations. Calculate per-channel 8-bit RGB means across all pixels, signed candidate-minus-reference channel deltas and Euclidean distance of the mean vectors; flag strictly above maximum. No resizing, alignment or assumption same dimensions or time.

Both explicitly authorized regular local MP4s opened with POSIX no-follow descriptors under root; same inode refused; each ≤512 MiB, ≤600 s, ≤4096 per side and ≤8.5M pixels; 15 s per subprocess and 120 s total. Exit 0 no sampled pair flag, 1 review, 2 invalid/incomplete/unavailable. Seek positions requested, not verified PTS. RGB means can mask spatial/color differences; region motion, crop, lighting, compression or display transform alter results. Does not verify patch identity, registration, perceptual color difference, calibration, gamut or artistic quality. Inspect actual frames. No editing, installations, network, uploading or publication.
