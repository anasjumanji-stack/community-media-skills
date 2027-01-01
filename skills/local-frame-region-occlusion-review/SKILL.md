---
name: local-frame-region-occlusion-review
description: Screen the fraction of pixels matching a known explicit reference RGB marker within a declared ROI across actual sampled local MP4 frames; proxy for marker visibility and possible occlusion, not object identification.
---

# Local frame region occlusion review

Require an expressly authorized local root, relative MP4, 1–20 ordered sample seek times, a known original/authorized marker swatch (#RRGGBB), a normalized ROI [left, top, right, bottom], maximum Euclidean RGB distance (0 to sqrt(3×255²)), and minimum matching fraction (0–1).

```sh
python scripts/review.py --root /authorized/local --video draft.mp4 --times 0.2 4 9 --swatch '#FF0000' --roi 0.1 0.2 0.3 0.4 --distance 25 --min-fraction 0.60
```

Use installed Python 3, FFmpeg, FFprobe and Pillow. Decode actual frames with default display autorotation; RGB conversion and no resampling. Round normalized ROI inward (left/top ceil, right/bottom floor), require at least 2×2 px. Count all ROI pixels within inclusive Euclidean distance of chosen reference RGB. Report known swatch fraction and candidate when strictly below minimum; report actual pixel region/count. This differs from palette review: it tests a single explicit marker at a fixed supplied region over time, not whole-scene palette proportions.

POSIX no-follow regular MP4 under authorized root, ≤512 MiB, ≤600 s, ≤4096 per side and ≤8.5M px, 15 s per subprocess, 120 s total. Exit 0 no sampled flag, 1 review, 2 invalid/incomplete/unavailable. Requested seek times are not verified PTS. Lighting, compression, marker motion or same-color background can alter fractions; matching pixels cannot establish marker identity, visibility, occlusion, tracking, or legibility. Do not make automated claims; inspect actual frames. No editing, installation, network, uploading or publishing.
