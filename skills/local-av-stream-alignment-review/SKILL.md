---
name: local-av-stream-alignment-review
description: Review an explicitly authorized local MP4's audio and video stream time bases, declared start/duration, actual decoded presentation intervals, overlap, and start/end offsets against explicit tolerances. Use for offline timeline alignment screening, not lip-sync, narration-content synchronization, editing or publication.
---

# Local audio/video stream alignment review

Use on the final explicitly authorized MP4. Get the minimum expected overlapping coverage as a percent, maximum absolute audio-versus-video start and end offsets, and maximum tolerated discontinuity between adjacent presentation intervals from the task. Do not assume that equal headers or matching durations mean the content is synchronized.

```bash
python scripts/review.py --root ./authorized-project --video final.mp4 \
  --min-overlap-percent 99 --max-start-delta-ms 50 \
  --max-end-delta-ms 50 --max-discontinuity-ms 5
```

The examples are illustrative, not universal synchronization standards.

The helper probes exactly one real video and one audio stream and then independently examines actual decoded frame PTS records. It keeps the stream-declared start, duration, time base, start_pts and duration_ts distinct from actual decoded frame presentation intervals. Missing or inconsistent required header fields, missing actual timestamps or durations, duplicate/decreasing timestamps, and gaps/overlaps beyond the declared discontinuity tolerance require review. It does not synthesize timestamps or infer a last video-frame duration from nominal FPS.

- **Video:** interval starts at its actual decoded PTS in stream ticks and ends after the positive frame duration (or the frame's reported packet-duration field if frame duration is absent).
- **Audio:** interval starts at actual decoded PTS; its duration is decoded sample count divided by the explicit stream rate. A contradictory frame rate or reported duration is flagged.
- **Offsets:** signed audio minus video start/end, in milliseconds; positive means the audio boundary is later. Header offsets are reported separately, and declared-header versus observed-frame boundary discrepancies are screened against the same supplied boundary tolerances.
- **Overlap:** actual interval-union intersection is measured relative to the longer observed stream span, so gaps do not count as covered time. The report also gives span-only overlap and observed coverage durations. If decoded interval metadata is missing, overlap is unresolved rather than invented.

A pass is limited to the declared timeline checks on the decoded presentation records available in the file. Encoder priming, edit lists, intentional offsets and variable presentation cadence may account for review flags, but these measurements cannot identify the cause or verify lip-sync, spoken-word matching, recitation fidelity, music rights, player behavior or final media quality. Play the actual audio/video together and compare meaningful synchronized events when content alignment matters. Never shift, trim, pad, stretch, re-encode, edit metadata or publish from this report.

Exit 0 = declared timeline criteria met; exit 1 = review; exit 2 = invalid/unavailable or bounded extraction incomplete. Existing local FFprobe only. One explicit regular MP4 is opened read-only through safe POSIX no-follow descriptors; MP4 demux forced, external refs/nonlocal protocols disabled. File size, stream duration, frame entries, extracted log bytes and runtime are bounded; no networks, downloads, installs or automatic file writes. JSON stdout only.
