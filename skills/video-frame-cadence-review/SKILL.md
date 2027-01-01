---
name: video-frame-cadence-review
description: Inspect actual decoded video presentation timestamps in one explicitly authorized local MP4 and review duplicate, missing, nonmonotonic or irregular timestamp gaps against a declared frame-rate target. Use for offline timing/cadence QA, not visual frame duplication, internal motion, or media editing.
---

# Video frame cadence review

Use on the final explicitly authorized MP4, not on render settings, an advertised frame rate, or a thumbnail sheet. Get the intended presentation frame rate and acceptable timestamp-interval tolerance from the delivery requirements. Variable frame rate can be intentional; don't impose a constant target unless the task calls for one.

```bash
python scripts/review.py --root ./authorized-project --video final.mp4 \
  --expected-fps 30000/1001 --tolerance-ms 0.5
```

The helper uses already available FFprobe to decode frame metadata and analyzes the **actual frame PTS values** in the order FFprobe emits decoded frames, reporting first/last timestamp samples and complete summary counts. It compares adjacent presentation-time differences using the stream's time base and exact rational calculations. It does not sort timestamps, replace missing PTS with best-effort timestamps, or infer gaps across missing data.

- Duplicate PTS values, decreasing adjacent PTS, missing timestamps, and positive intervals differing from the declared expected interval beyond tolerance are separate review flags. The issue list is bounded and explicitly reports omitted entries; summary counts are complete for the successfully inspected stream.
- Observed presentation rate is (decoded frames − 1)/(last PTS − first PTS) only if every timestamp exists and the sequence is strictly increasing. The median positive adjacent interval is also reported. Container r_frame_rate, avg_frame_rate, declared frame count and duration are metadata only, not substitutes for actual timestamps.
- These checks do **not** assess image similarity, repeated visual frames, frozen scenes, subject movement, frame interpolation, internal animation, audio sync or visual quality. Even perfectly regular PTS can contain still images. Compare against intended delivery cadence and separately inspect actual visual movement and transitions. A last-frame duration is not established by adjacent PTS differences.

Exit 0: checked stream meets declared timestamp criteria; exit 1: timing needs review; exit 2: invalid, unavailable, or bounded extraction not complete. Missing or partial frame metadata must not be treated as a pass. The helper opens one regular local MP4 read-only with safe POSIX no-follow descriptors, forces the MP4 demuxer, disables external data references and nonlocal protocols, and bounds media duration, dimensions, observed frame entries, output bytes and process time. No network, installation, source edits, downloads or publication. If FFprobe is unavailable, stop.
