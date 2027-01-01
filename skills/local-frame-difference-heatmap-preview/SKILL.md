---
name: local-frame-difference-heatmap-preview
description: Create one non-overwriting PNG diagnostic showing reference and candidate actual local MP4 frames side by side with a per-pixel maximum absolute RGB difference heatmap at explicitly supplied paired seek times.
---

# Local frame difference heatmap preview

Require an authorized local directory, two explicitly authorized relative MP4 paths (reference and candidate, can be different times of the same file), one reference seek time and one candidate seek time, and an explicit new relative PNG output path under the same authorized root. Existing output or symlinks fail closed.

```sh
python scripts/preview.py --root /authorized/local --reference master.mp4 --candidate export.mp4 --reference-time 1.2 --candidate-time 1.3 --output comparison.png
```

Use existing Python 3, FFmpeg, FFprobe and Pillow. Decode actual frames in default FFmpeg display orientation, convert to 8-bit RGB, **require the same displayed raster dimensions** and do not resize or spatially align. Preview dimensions are 3× frame width and frame height plus a 34-pixel label header. Left reference, middle candidate, right heatmap scalar = max(|Rref−Rcan|, |Gref−Gcan|, |Bref−Bcan|). Fixed color ramp 0 black, 85 red, 170 yellow, 255 white. Color mapping is for diagnosis, never a source edit. Larger differences appear more luminous. Compare actual pixels only; color spaces are the decoded RGB interpretation, not a perceptually color-managed difference.

Input MP4s are POSIX no-follow local regular files under authorized root; ≤512 MiB, ≤600 s, preview frames ≤1280 per side and ≤1.5M pixels; displayed width ≥128, height ≥64; 15 s per subprocess, 120 s total. Output bounded at 24 MiB, newly created using O_EXCL no-clobber and no-follow, existing parent directory required; no directory creation or automatic filename. Only this diagnostic PNG is written, private by default. Exit 0 created, 2 invalid/incomplete/unavailable; JSON output identifies result. Seek positions requested, not verified PTS.

Heatmap changes can arise from motion, misalignment, edits, color conversion, encoding or real differences; matching pixels do not establish originality, artistic quality or absence of defects. Inspect original frames; do not infer which source is better, source authenticity, calibration or readiness. No media changes, installs, network, uploading or publishing.
