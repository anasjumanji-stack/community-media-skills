---
name: local-media-aspect-ratio-review
description: Inspect actual local MP4 video-stream raster dimensions, sample aspect ratio, declared display aspect ratio and rotation metadata, then compare the computable oriented display ratio to an explicit expected ratio and tolerance. Use for offline aspect-ratio QA, not resizing, cropping, visual frame analysis or publication.
---

# Local media aspect-ratio review

Use on the final authorized MP4. Get the intended **display** aspect ratio and allowed relative deviation in percent from delivery requirements; don't infer the intended orientation or ratio from file name, raster dimensions or platform.

```bash
python scripts/review.py --root ./authorized-project --video final.mp4 \
  --expected-ratio 9:16 --tolerance-percent 0.5
```

The helper probes the selected file using existing FFprobe. It requires exactly one real video stream. It reports visible raster dimensions, coded dimensions if supplied, sample aspect ratio (SAR), declared display aspect ratio (DAR), and rotation/display matrix metadata separately.

- The unrotated display ratio is raster width ÷ raster height × explicit SAR. It is not simply stored width divided by height when pixels are non-square. The helper compares this ratio to declared unrotated DAR; missing/invalid SAR or DAR and inconsistent metadata need review, not an assumed square-pixel result.
- The reported oriented display ratio reciprocates the computed unrotated ratio only for an unambiguous right-angle 90°/270° display rotation. Legacy rotate tag and display matrix are reconciled; 0°/180° leaves the ratio unchanged. Non-right-angle, malformed, reflected, scaled, sheared, perspective or conflicting display metadata is flagged rather than guessed. With no recorded rotation, no metadata-driven axis swap is applied.
- The relative error is absolute difference from expected ratio divided by expected ratio, as a percentage. Exact rational arithmetic determines flags; rounded presentation values are informational.

Exit 0 = computable display ratio meets declared tolerance and metadata checks; exit 1 = mismatch, ambiguous or incomplete display metadata requiring review; exit 2 = invalid/unavailable local probe. This is metadata-level QA, not proof of actual content proportions, correct rendering, black bars, safe areas, cropping, or display behavior of every player. Inspect actual playback if those matter. Never change metadata, rotate, resize, crop, re-encode or publish as part of this skill.

The helper reads a single explicit regular local MP4 through POSIX no-follow descriptors, forces the MP4 demuxer, disables external references and nonlocal protocols, and bounds file size, media dimensions/duration, FFprobe output and runtime. JSON stdout only; no network, installs, automatic file writes or account access.
