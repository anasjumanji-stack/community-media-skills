---
name: local-frame-edge-density-review
description: Measure the fraction of actual sampled local MP4 pixels with a forward luminance difference at or above an explicit threshold within a normalized ROI; screen composition density without claiming sharpness or legibility.
---

# Local frame edge density review

Require a user-authorized local root, relative MP4, 1–20 ordered seek times, integer grayscale difference threshold (1–255), normalized ROI (left, top, right, bottom in [0,1]), and acceptable min/max edge coverage fractions.

```sh
python scripts/review.py --root /authorized/local --video draft.mp4 --times 0.2 4 9 --threshold 24 --roi 0.1 0.1 0.9 0.9 --minimum 0.05 --maximum 0.45
```

With existing Python 3, FFmpeg, FFprobe and Pillow, extract actual frames with default FFmpeg display autorotation. Convert to Pillow grayscale L. Round left/top ROI inward with ceiling and right/bottom inward with floor; calculate max of absolute right and down neighbor differences for pixels with both neighbors inside the ROI. Count as edge when the maximum is at least the threshold. Report tested pixels, count, fraction and actual ROI pixel geometry. Report review for coverage outside the explicit inclusive interval. No resizing.

The root and file use POSIX no-follow regular-file descriptors; file ≤512 MiB, ≤600 s, ≤4096 pixels per side, ≤8.5M pixels, 15 s per subprocess, 120 s total. Exit 0 no sampled flag, 1 review, 2 invalid/incomplete/unavailable. Seek times are requested, not measured frame PTS. Density is dependent on raster resolution, texture, intentional detail, noise and contrast. It is not object detection, sharpness, text legibility, design or accessibility certification. Review actual visual context, especially intentional minimal or highly textured scenes. No editing, installing, networking, or publishing.
