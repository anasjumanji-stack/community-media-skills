---
name: local-frame-pixel-artifact-grid-review
description: Screen sampled actual local MP4 frames for candidate grid-boundary discontinuities by comparing declared block-grid luminance finite differences against nearby interior differences; not codec artifact certification.
---

# Local frame pixel artifact grid review

Require explicit authorized local root and relative MP4, 1–20 ordered seek times, block period (4–64 px), horizontal and vertical phase offsets (0 to block size−1), minimum mean boundary difference (strictly positive through 255) and minimum boundary/interior ratio (1–100).

```sh
python scripts/review.py --root /authorized/local --video draft.mp4 --times 0.2 4 9 --block-size 8 --phase-x 0 --phase-y 0 --min-ratio 2 --min-boundary 8
```

With installed Python 3, FFmpeg, FFprobe and Pillow, decode actual frames, default FFmpeg display autorotation, grayscale L conversion. Independently compare the mean absolute adjacent-pixel differences at declared vertical and horizontal raster grid boundaries (boundary index congruent to phase) against adjacent-pair differences one pixel before or after a boundary. Exclude outermost raster edge, require three blocks per frame dimension, report exact sample counts, means, ratio (null if interior mean zero) and zero-interior indicator. Candidate if boundary mean meets minimum and ratio meets minimum (or interior is zero). Both orientations reported separately.

Bound regular-file no-follow POSIX local MP4 ≤512 MiB, ≤600 s, ≤4096 per side and ≤8.5M pixels; 15 s per process and 120 s total. Exit 0 no sampled flag, 1 review, 2 invalid/incomplete/unavailable. Requested seek positions are not verified PTS. This is a spatial proxy for a particular period and phase in decoded raster. Regular drawings, pixel art, tile patterns and real object edges can flag; codec blocking may appear at other scales/phases or be absent at sampled times. It cannot certify compression quality. Inspect imagery and compare with master as appropriate. No editing, installing, network, upload or publication.
