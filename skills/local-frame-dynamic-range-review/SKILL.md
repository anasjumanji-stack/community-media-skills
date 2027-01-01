---
name: local-frame-dynamic-range-review
description: Measure sampled actual MP4 frames for grayscale percentile contrast and near-shadow and near-highlight pixel fractions against explicit thresholds, without grading or certifying source dynamic range.
---

# Local frame dynamic range review

When reviewing exposure or contrast candidates in authorized local video, ask for an authorized directory, relative MP4, 1–20 ordered seek times, luminance shadow and highlight markers (integer 0–255, shadow < highlight), minimum percentile span (0–255) and maximum allowed fraction for either near-clip bucket (0–1).

```sh
python scripts/review.py --root /authorized/local --video draft.mp4 --times 0.2 4 9 --shadow 8 --highlight 247 --min-span 80 --max-clip 0.12
```

Requires installed Python 3, FFmpeg, FFprobe and Pillow; never installs. The helper decodes selected actual video frames, applies FFmpeg's default display autorotation and converts decoded RGB to Pillow grayscale L. It calculates exact histogram nearest-rank P05/P50/P95 and P95−P05; fractions at/below shadow and at/above highlight markers are reported separately. It flags span strictly below the minimum or either fraction strictly above the declared maximum. No resampling, no input writes. Paths are restricted to a relative regular MP4 with POSIX no-follow opening within the authorized root; file ≤512 MiB, ≤600 s, ≤4096 per side and ≤8.5M pixels, 15 s per process and 120 s total.

Exit 0: no sampled threshold flag. Exit 1: candidates require visual review. Exit 2: invalid, incomplete or unavailable. A naturally dark object or bright sky may be intentional. These are decoded 8-bit grayscale distribution proxies, not actual camera sensor clipping, HDR range, exposure, scene brightness changes, platform readiness or artistic quality. Seek times are requested positions, not verified PTS. Do not diagnose from histogram alone or edit/upload/publish.
