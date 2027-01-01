---
name: local-frame-histogram-drift-review
description: Compare complete normalized grayscale histograms of actual local MP4 frame pairs requested at explicit times using total variation distance; screen distribution change for continuity review without asserting scene identity.
---

# Local frame histogram drift review

Require explicitly authorized local directory, relative MP4, 1–10 distinct pairs with ordered times, histogram bins (8, 16, 32, 64, 128 or 256), maximum allowed total variation distance (0–1).

```sh
python scripts/review.py --root /authorized/local --video draft.mp4 --pair 1.2 2.5 --pair 7 10 --bins 32 --max-distance 0.30
```

Use installed Python 3, FFmpeg, FFprobe and Pillow. Decode actual frames with default display autorotation, convert RGB to Pillow 8-bit grayscale L. Bin all pixel values into fixed equal-width bins, normalize per-frame counts by pixel population. For each pair report normalized histograms, total variation distance (half sum of absolute normalized differences) and intersection (1 minus distance). Flag strictly above maximum threshold. Cache histogram counts only for reused timestamps. No resampling or actual pixel comparisons.

Safe POSIX no-follow regular local MP4 ≤512 MiB, ≤600 s, ≤4096 per side and ≤8.5M pixels; 15 s per subprocess and 120 s total. Exit 0 no selected pair flag, 1 review, 2 invalid/incomplete/unavailable. Seek times are requested, not verified PTS. Distribution shift can be intentional due to scene cuts, motion or color changes; spatially distinct imagery can have identical histograms. This does not detect all scene changes, brightness changes outside samples, motion, exposure faults or continuity errors. Review actual frames in context. No editing, uploading, installs, network or publication.
