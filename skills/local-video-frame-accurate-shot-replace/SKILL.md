---
name: local-video-frame-accurate-shot-replace
description: Replace one explicitly selected interior frame interval in an authorized CFR H264/AAC draft with a separately rendered silent shot, preserving the original full audio via stream copy and checking count, durations and decoded audio identity. Create only a new private candidate.
---

# Frame-accurate local shot replacement

Use after reviewing an original draft and a separate original visual replacement. Specify zero-based half-open video-frame interval [start,end), not guessed seconds. Requires existing local FFmpeg/FFprobe, POSIX no-follow descriptors and /proc/self/fd. Source H264/yuv420p with one AAC audio stream, no other streams, square pixels, exact CFR average/rate; replacement silent H264 with matching size, pixel format, cadence and exactly end-start frames.

```sh
python scripts/replace.py --root authorized-project --source draft.mp4 --replacement revised-shot.mp4 --start 96 --end 192 --output candidate.mp4
```

The helper decodes and re-encodes the video, trims before/after by frame index, joins the revised shot, and stream-copies all source audio. It checks expected frame count, stream duration, full decode, and exact SHA-256 equality of canonical decoded PCM32 samples. It requires interior intervals, explicitly new output in the same authorized directory, and refuses an existing output. It never touches the original or adapts the recording. If a technical check fails, treat only the new output as an incomplete candidate; do not upload. Source audio must already be authorized for this use; no public recording acquisition. Rights, exact sync, visible text, scene coherence and visual quality still require review. Limits files 512 MiB, 600 seconds, up to 1920 per side, 60 fps, 180-second encode, no external references, publishing or network access.
