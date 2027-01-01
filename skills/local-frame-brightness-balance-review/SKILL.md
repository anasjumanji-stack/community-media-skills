---
name: local-frame-brightness-balance-review
description: Compare median decoded grayscale luminance of two explicit nonoverlapping normalized regions within actual sampled local MP4 frames, at a declared tolerance; screen regional imbalance without grading lighting or visual quality.
---

# Local frame brightness balance review

Require explicit authorized local directory, relative MP4, 1–20 ordered sample seek times, two nonoverlapping normalized ROIs (left, top, right, bottom within [0,1]) and maximum absolute median luminance difference (0–255). For a left/right comparison, specify the halves; use other disjoint rectangular regions if appropriate.

```sh
python scripts/review.py --root /authorized/local --video draft.mp4 --times 0.2 4 9 --roi-a 0 0 0.5 1 --roi-b 0.5 0 1 1 --tolerance 35
```

Uses already-installed Python 3, FFmpeg, FFprobe and Pillow. Decode actual frames in FFmpeg default display orientation, convert RGB to Pillow grayscale L. Round region left/top inward to ceiling and right/bottom inward to floor, requiring at least 2×2 pixels; compute exact median from the grayscale histogram (average middle two for even sample size). Report both actual pixel region geometries, sample populations, medians, signed A-minus-B and absolute differences. Flag if absolute difference strictly exceeds tolerance.

POSIX no-follow regular MP4 under authorized root, ≤512 MiB, ≤600 s, ≤4096 per side and ≤8.5M pixels, 15 s each subprocess, 120 s total. Exit 0 no sampled threshold flag, 1 review, 2 invalid/incomplete/unavailable. Seek times requested, not measured PTS. Compare within each frame, not across frames or within HDR light values. Unequal medians can be deliberate; equal medians do not establish balanced lighting, contrast, exposure, text readability, or quality. Inspect actual imagery. Never edit, download, install, upload or publish.
