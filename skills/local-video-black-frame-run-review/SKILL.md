---
name: local-video-black-frame-run-review
description: Screen consecutive whole-frame near-black samples at a fixed declared time grid in a local MP4; report sample-run spans without asserting continuous black intervals or full detection.
---

# Local video black frame run review

Require expressly authorized local root and relative MP4, grid start and end, step (0.1–60s; 2–40 samples), integer grayscale near-black cutoff (0–64), and minimum near-black whole-frame pixel coverage (0.80–1.00).

```sh
python scripts/review.py --root /authorized/local --video draft.mp4 --start 0 --end 9 --step 0.5 --luma 16 --min-coverage 0.98
```

With existing Python 3, FFmpeg, FFprobe and Pillow, decode actual frames at evenly spaced requested times from start up to end, default autorotation, convert RGB to grayscale L. Count all pixels at or below the cutoff; mark sample candidate if fraction meets minimum. Group consecutive candidate samples, report first/last sample times, count and difference in requested times. Failed or noncandidate samples break runs. A singleton has span zero. No resizing.

POSIX no-follow regular MP4 under explicit root, ≤512 MiB, ≤600 s, ≤4096 per side and ≤8.5M pixels, 15 s per subprocess and 120 s total. Exit 0 no candidate, 1 candidate(s), 2 invalid/incomplete/unavailable. Requested positions are seek times, not measured PTS; sample spans cannot establish contiguous darkness between samples, onset/end, short black frames between samples, or full-stream detection. Intentional fades, dark scenes or animation may flag. Inspect context. No editing, installs, network, uploads or publication.
