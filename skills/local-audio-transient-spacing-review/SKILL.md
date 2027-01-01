---
name: local-audio-transient-spacing-review
description: Report bounded windowed PCM sample-peak onset events, hysteretic re-arm, and minimum accepted event spacing in one explicitly authorized local WAV. Use for repeatable transient-like peak-spacing diagnostics, not note, beat, syllable, speech, or audio-quality judgments.
---

# Local audio transient spacing review

Choose the exact authorized local PCM WAV, analysis window, high sample-peak threshold, lower re-arm threshold, and minimum accepted crossing spacing. Thresholds and timing are task-specific rather than universal.

```sh
python scripts/review.py --root ./authorized-audio --wave final.wav \
  --window-ms 20 --high-peak-dbfs -12 --low-rearm-peak-dbfs -24 \
  --min-spacing-ms 120
```

Nonoverlapping windows use the largest absolute PCM sample across channels. At the start the detector is armed. An armed window at or above the high threshold records a crossing and disarms. A later window at or below the lower threshold re-arms it; intermediate values do not. A crossing within the minimum spacing from the previous accepted crossing is listed as suppressed, does not advance the accepted event time, and disarms until another low re-arm window. Equality to the spacing is allowed. The partial final window is retained.

Event time is the beginning of the crossing window, an estimate at the selected analysis cadence, not the exact audible onset. The strongest channel and discrete peak position inside that window are additional diagnostics, not onset identification. Compare accepted and suppressed event spacing against the intended visual/action rhythm using authorized playback where appropriate. A file with no threshold crossings is a completed diagnostic, not proof that there are no acoustic transients. Noise, sustained sound and low-frequency peaks can trigger the thresholds. No music/beat transcription, pronunciation, pitch, true-peak measurement, automatic retiming, filtering, editing or publication.

Exit 0 = analysis completed (whether or not there were events); exit 2 = invalid/unavailable. JSON stdout only. Safe POSIX no-follow root-relative regular-file opens. Limits: 128 MiB, 600 seconds, 32 million interleaved samples, 20,000 windows, 1–8 channels, 8–96 kHz, unsigned 8-bit or signed little-endian 16/24/32-bit uncompressed PCM. Window 5–100 ms; high threshold −80..0 dBFS, low −100..−1 dBFS and at least 0.5 dB lower; spacing from chosen window length through 10000 ms. Standard library only, no network, installs or writes.
