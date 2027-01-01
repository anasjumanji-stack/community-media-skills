---
name: local-frame-temporal-noise-screen
description: Screen corresponding decoded grayscale pixels in a user-declared static ROI over explicit close MP4 frame pairs for temporal differences; not a true sensor or compression noise measurement.
---

# Local frame temporal noise screen

Require authorized local root, relative MP4, 1–10 distinct ordered timestamp pairs spaced 1–500 ms, matched normalized ROI rectangle [left, top, right, bottom], integer minimum absolute pixel luminance difference [1,255], maximum fraction of pixels meeting minimum [0,1], and explicit confirmation that the designated ROI is expected static in every pair. Omit moving or changing regions/pairs; without that declaration the helper refuses measurement.

```sh
python scripts/review.py --root /authorized/local --video draft.mp4 --pair 1.1 1.2 --pair 4.1 4.2 --roi 0.1 0.2 0.4 0.6 --min-delta 5 --max-fraction 0.20 --static-expected
```

Existing Python 3, FFmpeg, FFprobe and Pillow. Decode actual frames in default display orientation, crop the exact same inward-rounded ROI (≥2×2 pixels), convert RGB to 8-bit grayscale L, compare corresponding pixels with no resizing or alignment. Report fraction meeting absolute threshold, mean absolute difference, RMS difference and signed mean difference; flag fraction strictly above maximum. Distinguish uniform shifts from bidirectional changes using signed mean as context, not proof.

Safe POSIX no-follow regular MP4, ≤512 MiB, ≤600 s, ≤4096 per side and ≤8.5M pixels; 15 s per subprocess and 120 s total. Exit 0 no sampled flag, 1 review, 2 invalid/incomplete/unavailable or static declaration absent. Seek times requested, not verified PTS. The declaration is not verified by software; motion, scene changes, unstable light, codec variation or registration can all change differences. Cannot establish noise source/strength, temporal flicker, sensor SNR, overall quality or denoising requirement. No automated motion exclusion or false noise classification; inspect imagery. No edits, installations, network, uploads or publication.
