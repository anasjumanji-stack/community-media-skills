---
name: local-png-alpha-bounds-review
description: Measure exact selected alpha-threshold support bounds, four canvas margins, fully transparent and opaque counts, and optional minimum-margin flags from one authorized local straight-alpha PNG. Use to review transparent cutout and overlay geometry before placement; not visual matting or rights assessment.
---

# Local PNG alpha bounds review

Use when a transparent local asset appears too tightly cropped or has unexplained transparent padding. Declare the minimum alpha considered part of its foreground and the minimum required margin in pixels, if any.

```sh
python scripts/review.py --root ./approved-art --image overlay.png --threshold 16 --minimum-margin 12
```

The helper reads one authorized regular PNG basename without following symlinks or directory traversal. It requires single-frame RGBA PNG, at most 4 MiB compressed and 1024 × 1024 pixels, with existing Pillow. No downloads, edits, rendered preview, installation or file output.

A pixel belongs to the selected support when alpha ≥ threshold (integer 1–255). The reported extent is an inclusive-left/top, exclusive-right/bottom rectangle on the native image grid. Report exact transparent (0), partial (1–254), opaque (255), and selected support counts; four margins; and per-edge flags only against the explicitly supplied minimum. Fully empty support has null rectangle and null margins and requires review, not a fabricated zero-sized visible object. RGB values at transparent pixels do not matter for this alpha-only calculation.

Inspect the original and actual final composite separately. Small fringe pixels, a shadow, stray marks or a large transparent margin may be intentional; these measurements do not identify an object, determine alpha convention, certify a safe placement, establish rights, or imply the asset should be cropped.
   
```sh
python -B -m unittest discover -s scripts -p test_review.py -v
```
