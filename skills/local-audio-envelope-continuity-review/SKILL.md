---
name: local-audio-envelope-continuity-review
description: Flag coarse per-channel RMS discontinuities between adjacent assessable windows of one explicitly authorized local integer PCM WAV using a declared absolute dB-jump threshold. Use for offline envelope continuity diagnostics, not reference-audio drift, sample-accurate splice detection, or audio edits.
---

# Local audio envelope continuity review

Choose an explicitly authorized local WAV and declare a nonoverlapping RMS window length, maximum permitted absolute dB jump between adjacent windows, and RMS activity floor. These diagnostic thresholds are task-specific; they are not a universal audio-quality rule.

```sh
python scripts/review.py --root ./authorized-audio --wave final.wav \
  --window-ms 500 --max-rms-jump-db 8 --rms-activity-floor-dbfs -55
```

For each channel/window (including partial final window), compute unweighted RMS normalized to signed PCM full scale and its dBFS level. A zero-RMS or below-floor window is unassessable. Compare only immediately adjacent windows for which both channel measurements are assessable; do not bridge quiet intervals. The signed jump is next RMS dBFS minus preceding RMS dBFS. A transition flags only if the absolute jump is strictly greater than the declared threshold; equality does not flag. Unassessable transition values are null. The reported boundary is a coarse analysis boundary, not a sample-accurate edit location or proof of a discontinuity in the waveform.

Review flagged timestamps, signed direction and intended audio structure. A sudden RMS jump may reflect natural performance, scene change or intentional editing, and the coarse ratio alone cannot determine cause, audibility, clipping, phase, dynamic range, pronunciation, or production quality. This is a sequential diagnostic within one file, not an alignment or drift comparison against a reference. No gain changes, filtering, smoothing, crossfades, repair, audio replacement or publication.

Exit 0 = at least one assessable adjacent channel pair, no declared flags; exit 1 = one or more flags or no assessable pairs; exit 2 = invalid/unavailable. JSON stdout only. Safe POSIX no-follow root-relative regular-file opens. Limits: 128 MiB, 600 seconds, 32 million interleaved samples, 2400 windows, 1–8 channels, 8–96 kHz, unsigned 8-bit or signed little-endian 16/24/32-bit uncompressed PCM. Window 250–10000 ms, absolute threshold .1–60 dB, floor −100..−10 dBFS. Standard library only; no writes, installs, or network.
