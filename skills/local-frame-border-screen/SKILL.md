---
name: local-frame-border-screen
description: Screen selected actual frames of an explicitly authorized local MP4 for possible near-black edge strips, with declared luminance, dark-pixel fraction and extent limits. Report candidates and dark-art ambiguity without cropping or asserting that a border is a black bar.
---

# Local frame border screen

Use when an editor wants a repeatable, offline review of possible letterbox/pillarbox edges at specific times. Require an explicitly authorized local directory and relative MP4, ordered sample times, maximum 8-bit grayscale luminance (0–64), per-line dark fraction (0.80–1.00), and maximum strip extent per corresponding frame dimension (0.01–0.25).

Run with installed Python 3, Pillow, FFmpeg and FFprobe:

```sh
python scripts/review.py --root /authorized/local/directory --video draft.mp4 --times 0.2 4 9 --threshold 16 --dark-fraction 0.95 --max-strip-fraction 0.20
```

The helper opens only a regular MP4 under that directory using no-follow POSIX descriptors; bounds 512 MiB, 600 s, 4096 pixels per side and 8.5M pixels, 1–20 distinct ordered times, 15 s per subprocess, 120 s total. It decodes actual frames, honors default FFmpeg autorotation, converts RGB to Pillow 8-bit grayscale, counts pixels at/below threshold per complete row/column, and counts contiguous qualifying lines inward from each edge up to the chosen cap (at least one pixel). It reports candidate extent, next line darkness, cap reached and whether a threshold transition occurs. Whole-frame darkness is separately flagged as ambiguous. Pixel measurements describe the actual decoded raster; no display pixel-aspect adjustment or resampling is applied. Sample times are requested seek positions, not measured frame PTS.

Exit 0 means no candidate at sampled frames, 1 means a candidate or dark-frame ambiguity needs visual review, 2 means invalid/incomplete/unavailable. A near-black candidate could be intentional dark imagery, a fade, shadow, a matte, or a genuine border. Edge strips need not be uniform black; caps truncate estimates. Do not infer artistic intent, actual black bars, continuous presence outside the sampled times, or platform readiness. Inspect actual frames in context before deciding whether a change is appropriate. This tool never crops, edits, uploads, installs software, opens URLs, or publishes. If dependencies or safe input support are unavailable, stop and report it.
