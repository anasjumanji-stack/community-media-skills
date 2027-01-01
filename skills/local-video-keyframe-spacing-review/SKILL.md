---
name: local-video-keyframe-spacing-review
description: Describe actual FFprobe selected video packet K-flag presentation timestamp gaps against a declared maximum, without claiming closed GOP, IDR, seek performance or video quality.
---

# Local video keyframe spacing review

Require explicitly authorized local root, relative MP4, and exact declared maximum observed spacing in seconds (0.001–600).

```sh
python scripts/review.py --root /authorized/local --video draft.mp4 --max-gap-seconds 2
```

Uses existing Python 3 and FFprobe. Reads selected video stream metadata and actual packets' PTS and K flags. Sort K-flagged packets with observed PTS by presentation order (packet decode order can differ); measure adjacent positive differences in exact time base. Report counts, first/last key-packet PTS, min/median/mean/max gaps, up to 20 longest gaps and count strictly above maximum. Missing packet flags/key PTS, duplicate key PTS, or fewer than two measured key points require review. Beginning and ending spans beyond observed flagged packets are excluded; unknown timestamps can make measured gaps incomplete.

POSIX no-follow regular MP4 under authorized root, ≤512 MiB, ≤600 s, ≤4096 per side / ≤8.5M px and ≤36000 video packets, 64 KiB metadata and 8 MiB packet output, 15s probe and 90s packet scan. Exit 0 no observed gap above threshold, 1 review, 2 invalid/unavailable. Packet K flag is not proof of independently decodable IDR, closed GOP, seeking behavior, encoder configuration, network streaming quality or visual readiness. No video edits, installs, network, upload or publication.
