---
name: local-frame-safe-crop-compare
description: Produce one non-overwriting PNG preview of two explicit normalized source/candidate crop regions from actual authorized local MP4 frame timestamps, fit to equal specified panels with aspect-preserving resize and padding, not source edits.
---

# Local frame safe crop compare

Require explicitly authorized local root, relative source and candidate MP4 paths, independent seek timestamps, explicit reference/candidate normalized ROI rectangles [left, top, right, bottom] and target panel width 128–1024, height 64–1024, product ≤1M pixels; explicit new relative PNG output path.

```sh
python scripts/preview.py --root /authorized/local --reference master.mp4 --candidate export.mp4 --reference-time 1.2 --candidate-time 1.3 --reference-roi 0.1 0.2 0.8 0.9 --candidate-roi 0.2 0.1 0.7 0.8 --width 480 --height 640 --output comparison.png
```

Existing Python 3, FFmpeg, FFprobe, Pillow. Decode actual frames with default FFmpeg display autorotation, RGB conversion. Round each ROI inward, require ≥2×2 pixels. Independently fit crop inside exact requested panel using aspect-preserving Lanczos resize (can upscale; reported) and neutral gray padding; no stretching or additional crop. Generate side-by-side labelled reference/candidate preview of dimensions 2×panel width and panel height +34 header. Report actual source frame and crop geometry, resized content size, panel content offset, upscale flag. Unlike a full-frame difference heatmap this intentionally allows different source rasters and independently specified crop boxes, and **does not compute pixel differences**.

Safe POSIX no-follow regular MP4 under authorized root; each ≤512 MiB, ≤600s, ≤4096 px per side / ≤8.5M pixels. 15s per subprocess, 120s total. PNG bounded 24 MiB; new private O_EXCL no-clobber/no-follow output only, parent directory must exist. Exit 0 created, 2 invalid/unavailable. Requested timestamps not verified PTS. Diagnostic resizing and padding alter appearance; visually compare but don't infer identity, readability, crop correctness, artistic quality or platform readiness. No source edits, installs, network, upload/publication.
