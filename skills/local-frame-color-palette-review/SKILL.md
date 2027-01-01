---
name: local-frame-color-palette-review
description: Compare actual sampled local MP4 RGB color proportions against an explicitly supplied authorized reference palette using Euclidean RGB distance and a declared match fraction; report unmatched colors without design compliance claims.
---

# Local frame color palette review

Require a user-authorized local root, relative MP4, 1–20 ordered seek times, 1–12 original or authorized palette colors as unique quoted #RRGGBB, maximum Euclidean RGB distance (0 to sqrt(3×255²)), and minimum fraction of samples matching any palette color (0–1).

```sh
python scripts/review.py --root /authorized/local --video draft.mp4 --times 0.2 4 9 --palette '#102030' '#E0A650' '#FFFFFF' --distance 30 --min-match 0.50
```

Use existing Python 3, FFmpeg, FFprobe and Pillow. Decode actual frames, default display autorotation, RGB conversion. Deterministically sample a regular grid of pixel centers at stride 1 or greater (≤262144 sampled pixels/frame); report stride/count. Assign each sample to the nearest palette RGB by squared Euclidean distance if within the inclusive threshold; tie goes to first palette color and counted separately. Report each color proportion over all samples, total match/unmatched fractions, review if match is strictly below the minimum. These are proportions of supplied reference colors, not automated extraction of a complete dominant palette or color-managed/perceptual matching.

POSIX no-follow regular-file input under explicit root; ≤512 MiB, ≤600 s, ≤4096 pixels per side, ≤8.5M pixels, 15 s per subprocess, 120 s total. Exit 0 no sampled flag, 1 review, 2 invalid/incomplete/unavailable. Seek times are requested rather than actual PTS. RGB distance is not perceptual distance, gamut, branding compliance, legibility or quality; grid sampling may miss tiny regions, and intentional accents/shadows may be unmatched. Inspect frames and do not infer design approval. No edits, installs, networking or publishing.
