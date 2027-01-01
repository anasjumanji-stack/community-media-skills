---
name: local-h264-square-pixel-metadata-fix
description: Explicitly repair or declare square-pixel sample aspect metadata in an authorized local H264 MP4 that already has the intended raster dimensions, without re-encoding pixels or audio. Verify decoded stream sample identity before accepting a new private candidate.
---

# Square-pixel metadata repair

Use only after independently verifying the intended raster aspect and that pixels should be square. Do not stretch or correct a genuinely anamorphic source. Requires existing FFmpeg/FFprobe, POSIX no-follow descriptors and /proc/self/fd.

```sh
python scripts/fix.py --root authorized-project --source draft.mp4 --output square.mp4 --width 720 --height 1280
```

H264/yuv420p source with at most one AAC audio stream, no other streams, maximum 512 MiB, 600 seconds, 1920 each side and 60 fps. Copies video/audio bitstreams while explicitly setting H264 VUI sample aspect ratio to 1:1 and container display aspect ratio matching existing raster. Output must be a new same-directory filename; no source mutation or overwrite. Verify actual output SAR 1:1, unchanged raster and stream count, full decoded canonical video and PCM32 audio SHA256 equality, and stream duration unchanged within 2 ms. Exact sample comparison does not certify presentation timing, visual quality, rights, or publication approval. If a check fails, retain only as a candidate and do not publish. No download, network, upload, editing of the content, or action on unrelated files.
