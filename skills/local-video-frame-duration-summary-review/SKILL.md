---
name: local-video-frame-duration-summary-review
description: Describe actual decoded MP4 frame presentation dwell intervals using adjacent positive PTS differences, histogram bins, quantiles and longest intervals; not expected cadence validation or visual-quality certification.
---

# Local video frame duration summary review

Require explicitly authorized local directory, relative MP4, chosen histogram bin width in milliseconds (positive exact decimal/rational 0.001–600000), number of finite bins (1–200), and number of longest intervals to report (1–30).

```sh
python scripts/review.py --root /authorized/local --video draft.mp4 --bin-ms 10 --bins 20 --longest-count 10
```

Uses installed Python 3 and FFprobe only. Read stream metadata and actual decoded presentation timestamps and duration fields; for each immediately adjacent increasing PTS pair, compute difference in exact stream time base converted to milliseconds, attributed to earlier frame. Summarize min, nearest-rank P50/P90/P95/P99, max and mean. Histogram intervals are left-inclusive, right-exclusive; overflow bin starts at number of bins × width. Report longest dwell times with frame indexes and both presentation times. Terminal frame lacks a next PTS, so is omitted from histogram; independently report positive decoded last-frame duration/pkt_duration if available and explicitly distinguish these from observed dwell. Missing, duplicate, decreasing and inconsistent counts flag incomplete review; do not bridge gaps or infer missing times.

POSIX no-follow regular MP4 under authorized root; ≤512 MiB, ≤600 s, ≤4096 px per side, ≤8.5M pixels, ≤36000 frames, 64 KiB metadata/8 MiB frame output, 15 s probe/90 s frame decode. Exit 0 descriptive intervals complete except terminal frame; 1 timestamp limitations require review; 2 invalid/incomplete/unavailable. Distribution may indicate VFR timing or long intentional dwells, but it does not measure expected cadence, visual content motion, duplicate artwork, synchronization, or quality. No automatic editing, installs, download, networking, upload or publishing.
