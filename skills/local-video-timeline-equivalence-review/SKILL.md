---
name: local-video-timeline-equivalence-review
description: Independently compare decoded first-video presentation timestamps, frame durations and stream end metadata across original and edited local MP4s under a declared tolerance. Detect frame timing regressions after remux or re-encode without asserting sample equality or publishing.
---

# Timeline equivalence after a media edit

Use when a delivery edit should preserve the video timing. Explicitly select original and candidate local MP4 paths in an authorized project.

```sh
python scripts/review.py --root authorized-project --before original.mp4 --after corrected.mp4 --tolerance-ms 0.2
```

Requires local FFprobe, POSIX no-follow file descriptors, and /proc/self/fd. Compares the first video stream in presentation order; requires best-effort timestamps, nonnegative per-frame duration, stream start and duration, and time base. Convert exact rational ticks to elapsed time; compare absolute PTS, frame durations, counts, and stream end metadata within the declared tolerance. Missing metadata fails closed. Does not claim identical pixels, audio, other streams, or playback quality. Retain the original; investigate differences instead of overwriting. This helper makes no changes, external connections or publication decisions. Bounded local regular MP4 files up to 512 MiB, 600 seconds, 60 fps, at most 36,000 frames and 8 MiB/45 seconds per probe.
