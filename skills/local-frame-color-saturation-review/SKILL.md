---
name: local-frame-color-saturation-review
description: Measure sampled actual local MP4 frames for decoded RGB HSV saturation quantiles and the fraction strictly above an explicitly chosen threshold; flag candidates without asserting color quality.
---

# Local frame color saturation review

Use for a repeatable color distribution screen, requiring an explicitly authorized local directory, relative MP4, 1–20 ordered seek times, integer saturation threshold 0–255 and maximum fraction above that threshold 0–1.

```sh
python scripts/review.py --root /authorized/local --video draft.mp4 --times 0.2 4 9 --sat-threshold 230 --max-fraction 0.25
```

Requires installed Python 3, FFmpeg, FFprobe and Pillow. It decodes actual frames in FFmpeg's default display orientation, counts decoded RGB HSV saturation at every pixel rounded to nearest 8-bit integer: S = 255 × (max(R,G,B) − min(R,G,B)) / max(R,G,B), or zero if the denominator is zero. Reports nearest-rank P05, P50, P95, mean and the fraction strictly greater than the threshold. Flags that fraction strictly above the allowed maximum. No resampling. Safe POSIX no-follow regular MP4 within authorized root; 512 MiB, 600 s, 4096 per side and 8.5M pixels, 15 s per subprocess, 120 s total. No installation or network.

Exit 0: no flag in measured samples; 1: selected distribution requires visual review; 2: invalid/incomplete/unavailable. HSV saturation is not perceptual colorfulness, color gamut compliance or color clipping. Even dark pixels may have high saturation, and intentional art may be vivid. Actual HDR and color-managed output may differ. Seek times are requested, not measured PTS. Do not infer quality or continuous behavior; inspect frames. No editing, uploading, or publishing.
