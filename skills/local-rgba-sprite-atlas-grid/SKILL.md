---
name: local-rgba-sprite-atlas-grid
description: Build a native-size RGBA PNG sprite atlas from explicitly authorized equal-size PNG tiles in a fixed row-major grid, with zero-valued transparent gutters and verified exact tile reconstruction. Use for reusable original animation assets without resizing, masking, or automatic packing.
---

# Build a lossless sprite atlas grid

Use explicitly approved existing assets of the same dimensions. Supply a JSON manifest on stdin containing an ordered array of distinct regular PNG basenames, exact tile dimensions, columns and gutter in pixels. The helper reads only those named files in the specified authorized directory. It emits one PNG on stdout and a JSON atlas coordinate and SHA-256 receipt on stderr.

```json
{"tiles":["pose-a.png","pose-b.png","pose-c.png"],"tile_width":128,"tile_height":128,"columns":2,"gutter":4}
```

```sh
(set -C; python scripts/atlas.py --root ./approved-sprites < approved-atlas.json > new-atlas.png)
```

Specify a new output path only. The shell creates the redirected file; invalid input can leave an empty new destination. Preserve the receipt: each tile rectangle is inclusive left/top and exclusive right/bottom in pixel coordinates, from the top-left origin. Row-major placement uses the exact declared dimensions, with transparent zero-RGBA gutters around all sides, between tiles and in unused cells. No scaling, alpha masking, extrusion, blending, cropping, trimming, or automatic packing. Native decoded RGBA values including RGB hidden under alpha zero are preserved. Every tile can be exactly recovered by its listed rectangle. The helper reopens the final PNG and verifies all tile bytes and full output pixels.

Requires locally available Pillow; no dependency download or installation. Strict RGBA PNG only, no animated PNG, unsupported color-profile/transfer metadata, symlinks or traversal. Tile size at most 1024 × 1024, at most 64 tiles, gutter 0–32 pixels, atlas dimensions at most 2048 × 2048, 4 MiB per source and 32 MiB total compressed input. Other metadata is not preserved. The output is intended for a known straight-alpha texture pipeline. Verify application coordinate conventions, filtering/sampling, transparent edge artifacts, and rendering yourself; zero gutters do not guarantee mipmap bleed prevention. No art generation, network, publication, licensing or visual-quality certification.

```sh
python -B -m unittest discover -s scripts -p test_atlas.py -v
```
