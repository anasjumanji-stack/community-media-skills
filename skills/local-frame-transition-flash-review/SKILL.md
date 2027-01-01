---
name: local-frame-transition-flash-review
description: Screen closely spaced explicit pairs of actual local MP4 frames for per-pixel decoded grayscale crossings between declared dark and bright levels and delta; not photosensitivity or flash safety certification.
---

# Local frame transition flash review

Require expressly authorized local root, relative MP4, 1–10 distinct ordered timestamp pairs spaced 1–500 ms, integer dark maximum and bright minimum (0≤dark<bright≤255), minimum absolute grayscale delta (1–255), and maximum allowed crossing fraction (0–1).

```sh
python scripts/review.py --root /authorized/local --video draft.mp4 --pair 1.90 2.10 --pair 4.90 5.10 --dark 50 --bright 200 --min-delta 160 --max-fraction 0.25
```

Use installed Python 3, FFmpeg, FFprobe and Pillow, decoding actual frames with default display autorotation. Convert decoded RGB into Pillow 8-bit grayscale L; compare corresponding raster pixels, no registration or resizing. Count dark-to-bright pixels (first ≤dark, second ≥bright, difference ≥minimum) and bright-to-dark vice versa; disjoint directional counts and combined fraction reported. Flag combined fraction strictly above allowed maximum. This can detect opposite-direction pixel changes with no net average luminance jump.

Safe local no-follow POSIX regular MP4 ≤512 MiB, ≤600 s, ≤4096 px per side, ≤8.5M px, 15 s per subprocess, 120 s total. Exit 0 no selected pair flag, 1 review, 2 invalid/incomplete/unavailable. Requested positions are seek times, not verified frame PTS. This is not an exhaustive flash detector: motion or cuts may cause crossings; flashes between samples, repeated flash frequencies, saturated red transitions, area in visual angle, display luminance and HDR effects are not assessed. **Never infer photosensitivity safety, WCAG compliance, or viewer suitability from this tool, regardless of result.** Use professional/full-stream standards review where required. No media editing, installation, network, upload or publication.
