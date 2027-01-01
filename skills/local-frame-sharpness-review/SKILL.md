---
name: local-frame-sharpness-review
description: Extract explicitly selected frames from an authorized local MP4 and compute controlled normalized grayscale Laplacian variance and mean gradient against supplied thresholds. Use as a sampled edge/detail/blur review aid, not a sharpness certification, OCR, enhancement, or media editor.
---

# Local frame sharpness review

Use on the intended exported MP4 and explicitly chosen sample times. Obtain an analysis long-edge size and minimum normalized Laplacian variance from the task; optionally obtain a minimum mean gradient. Do not invent universal sharpness thresholds or apply one threshold across differently sized or unrelated content without validation.

```bash
python scripts/review.py --root ./authorized-project --video final.mp4 \
  --times 0.5 4.0 8.0 --analysis-long-edge 480 \
  --min-laplacian-variance 0.005 --min-mean-gradient 0.02
```

The values above are examples, not recommended targets. The helper uses already available FFmpeg/FFprobe and Pillow. It independently decodes actual frames at or just after each requested time, honors supported display rotation, converts to grayscale, and resizes in memory with Lanczos to the one declared analysis long edge while preserving the decoded pixel-matrix aspect ratio; non-square-pixel display transformations are not assessed. It rejects upsampling, unexpected frame geometry changes, or samples outside the actual video duration. No images are saved. Metrics use interior pixels only; grayscale values are normalized by 255:

- **Laplacian variance:** variance of the four-neighbor discrete Laplacian (four neighbors minus four times center), divided by 255².
- **Mean gradient:** mean of the horizontal and vertical absolute centered differences divided by 4×255.

Read the frame scores and explicit threshold flags; a lower score may reflect blur, deliberate soft lighting, simple composition, low contrast, an out-of-focus background, or a faded transition. A high score may reflect genuine edges, noise, compression artifacts, oversharpening or texture. These metrics do not resolve the cause or certify real detail, text legibility, visual fidelity, artistic quality, or internal motion. Use visual comparison of the same scene and analysis size, and inspect source and final footage manually where detail matters.

Exit 0: all sampled frames meet the supplied proxy thresholds. Exit 1: review one or more threshold flags. Exit 2: invalid/unavailable or sample extraction incomplete; never treat a partial measurement as a pass. This helper opens one regular local MP4 read-only through safe POSIX no-follow descriptors, forces the MP4 demuxer, disables external data references/nonlocal protocols, bounds its decoder output, runtime, media and sample counts, and prints JSON only. No downloads, installs, OCR, image enhancement, video editing, uploads or publication.
