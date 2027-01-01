---
name: local-alpha-composite-preview
description: Render one authorized straight-alpha PNG onto two explicitly chosen opaque RGB backgrounds in a lossless side-by-side PNG for manual transparency, fringe and edge inspection. Use for transparent overlays and cutouts before compositing into animation; not a matting correction or alpha extraction tool.
---

# Local transparent asset composite preview

Choose one authorized, strictly RGBA PNG and two opaque backgrounds. Review how a transparent asset appears over both bright and dark surroundings at unchanged pixel resolution.

```sh
python scripts/preview.py --root ./approved-art --image overlay.png --background-a 202020 --background-b F0F0F0 > new-preview.png
```

The helper uses an existing local Pillow installation; no network, installs or asset generation. It reads a single regular PNG basename (no symlinks or traversal), rejects other modes, animated PNGs and embedded color profiles, and bounds size to 4 MiB compressed and 1024 × 1024 pixels. The output is a side-by-side opaque RGB PNG, each panel equal to original dimensions, without resizing, text, padding, color grading or alpha modification. Source-over compositing uses Pillow's encoded channel arithmetic, not calibrated linear-light compositing. Fully transparent pixels' hidden RGB must not affect the result.

Inspect both panels at 100% for edge fringes, unexpected cutouts, opacity and blending. This doesn't determine whether alpha is premultiplied or repair corrupted alpha, establish rights, prove aesthetic quality, or replace checking the actual scene after compositing. Output goes to stdout only after successful checks. Redirect to an explicitly new authorized path, not the original.

```sh
python -B -m unittest discover -s scripts -p test_preview.py -v
```
