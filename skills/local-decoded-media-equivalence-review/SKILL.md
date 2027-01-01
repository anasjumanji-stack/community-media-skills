---
name: local-decoded-media-equivalence-review
description: Compare two explicitly authorized local MP4 files using full decoded video and PCM audio SHA-256 digests to check whether a metadata-only remux preserved their canonical media samples. Reports differences without changing either file.
---

# Local decoded media equivalence

Use when a remux or metadata repair should leave the media samples unchanged. Select two regular local MP4s from an authorized project. Do not compare unrelated private media or fetch remote sources.

```sh
python scripts/review.py --root authorized-project --before original.mp4 --after corrected.mp4
```

Requires local FFmpeg and FFprobe and POSIX no-follow descriptors exposed through /proc/self/fd. Else it reports unavailable. The helper reads both complete files and only the first video and first audio streams (both required). Video pixel formats must be identical and supported; the digest covers decoded raw pixels in that format, while audio is decoded to interleaved signed 32-bit PCM. Dimensions, pixel format, sample rate and channel count must match. Reported identity is limited to these canonical decoded samples, not file metadata, timing, color signaling, other streams, permissions or visual quality. Use separate cadence and audio/video timing reviews. On supported POSIX systems the helper anchors reads to file descriptors, disables external data references, checks input stat stability across decoding, and rejects symlinks and traversal, files over 1 GiB, durations over 600 seconds, and video above 1920x1920 or 60 fps. A changed digest or incompatible stream metadata yields review; malformed paths, unsupported streams and tool failures yield unavailable. No file is encoded, repaired, uploaded or published.
