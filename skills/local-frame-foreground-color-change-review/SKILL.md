---
name: local-frame-foreground-color-change-review
description: Compare decoded average RGB chromaticity and normalized grayscale luminance of an explicitly declared matched region across actual MP4 frame pairs; screen possible color continuity changes without identifying a foreground object.
---

# Local frame foreground color change review

Require authorized local root and relative MP4, 1–10 distinct ordered timestamp pairs, a fixed normalized rectangle (left, top, right, bottom) which the editor declares should show the same foreground element, and maximum total variation of mean RGB chromaticity and maximum absolute grayscale mean difference (both [0,1]).

```sh
python scripts/review.py --root /authorized/local --video draft.mp4 --pair 1 2 --pair 5 8 --roi 0.1 0.2 0.4 0.6 --max-chroma 0.15 --max-luma 0.25
```

Existing Python 3, FFmpeg, FFprobe and Pillow. Decode actual frames in default display orientation; convert to RGB, round ROI inward, require ≥2×2 px. Compute per-channel means; normalize each channel sum by total RGB sum (undefined and flagged if total is zero), and independently compute mean Pillow grayscale L divided by 255. Compare mean-channel chromaticity vectors via half their absolute-difference sum; report signed and absolute luminance mean difference. Flag strictly over either explicit maximum. No resizing.

Safe POSIX no-follow regular MP4, ≤512 MiB, ≤600 s, ≤4096 per side and ≤8.5M pixels; 15 s per subprocess, 120 s total. Exit 0 no sampled flag, 1 review, 2 invalid/incomplete/unavailable. Seek positions requested, not verified PTS. This is a fixed-region RGB proxy, not a perceptual or color-managed metric, segmentation, object identity, chroma channel measurement or subject tracking. Movement, background, lighting, rendering and compression can change means intentionally. Matching color does not establish matching content. Inspect actual frames. No editing, installs, networking, uploads or publication.
