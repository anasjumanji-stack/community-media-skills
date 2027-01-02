---
name: local-png-transparent-margin-trim
description: Produce a lossless native-resolution crop of one explicitly authorized straight-alpha RGBA PNG that removes only fully transparent outer padding, preserves requested transparent margins, and returns the exact original-canvas placement offset. Use to prepare animation overlays without discarding faint alpha or rescaling.
---

# Lossless transparent padding trim

Select a single approved PNG, and explicitly declare the number of transparent pixels to retain on all four sides of the nonzero-alpha support. This is a **production transform**, not a thresholded bounding-box estimate: any alpha value above zero must remain in the result, including faint shadows.

```sh
python scripts/trim.py --root ./approved-art --image overlay.png --margin 8 > new-overlay.png
```

The script accepts one regular RGBA PNG basename, at most 4 MiB compressed and 1024 × 1024 pixels, with existing Pillow. It rejects animated PNG, all-transparent images, unsupported color metadata, symlinks and path traversal. It also rejects an impossible requested margin; it does not invent new padding or silently reduce the requirement. All cropped pixels are exact decoded RGBA values, including hidden RGB inside the retained rectangle. Every discarded pixel must have alpha zero. No resizing, compositing, threshold clipping, art synthesis, color processing, network, or installation.

A successful run emits only a complete PNG on stdout and a JSON receipt on stderr containing the original size, output size, original inclusive-left/top exclusive-right/bottom crop rectangle, and x/y placement offset. Preserve the receipt: to restore the original visual position in a larger animation canvas, place the crop at that original offset. The helper verifies exact decoded crop bytes and visual support restoration; it does not preserve arbitrary source PNG metadata or RGB hidden in discarded transparent pixels. It cannot establish aesthetic quality, correct premultiplication, accessibility, rights or publication approval. Use an explicitly new output file; redirecting stdout is a shell action and must never overwrite the input or another asset.

```sh
python -B -m unittest discover -s scripts -p test_trim.py -v
```
