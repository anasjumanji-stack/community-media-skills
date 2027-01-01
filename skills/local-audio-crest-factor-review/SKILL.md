---
name: local-audio-crest-factor-review
description: Review per-channel, per-window discrete PCM sample peak-to-unweighted-RMS ratio (crest factor) against explicit low/high thresholds, with quiet windows unassessable. Use for offline local WAV diagnostics, not dynamic-range, perceived loudness, mixing, mastering, or audio modification.
---

# Local audio crest factor review

Choose one explicitly authorized local integer PCM WAV, a nonoverlapping analysis window, lower and upper diagnostic crest-factor bounds, and an RMS activity floor. Thresholds must suit the intended audio and are not universal targets.

```sh
python scripts/review.py --root ./authorized-audio --wave final.wav \
  --window-ms 1000 --min-crest-db 3 --max-crest-db 18 \
  --rms-activity-floor-dbfs -60
```

For each channel in each window (including the last partial window), compute the largest absolute discrete PCM sample and unweighted RMS, normalized to digital full scale. Crest factor is 20 log10(peak/RMS), in dB. A constant-magnitude waveform can have zero crest factor; an isolated peak within a mostly quieter window can have a high ratio. This ratio is sensitive to the chosen time window. An inactive channel-window (zero RMS or RMS below the activity floor) is unassessable: JSON crest factor null, never zero. Assessable values flag only when strictly below the declared minimum or above the declared maximum. Output includes per-channel extrema and counts, individual window metrics and flags.

A crest factor is not perceived dynamic range, LUFS, true peak, a clipping or compression diagnosis, or evidence of mastering quality. It is not a stereo balance measure: channels are analyzed separately, not compared. Review flag locations against the intended recording and authorized playback if useful. Never limit, normalize, compress, filter, trim, repair, replace or publish audio as part of this diagnostic.

Exit 0 = completed with at least one assessable channel-window and no declared flags; exit 1 = review flags or no assessable windows; exit 2 = invalid/unavailable. JSON stdout only. Safe POSIX no-follow root-relative regular-file opens. Limits: 128 MiB, 600 seconds, 32 million interleaved samples, 2400 windows, 1–8 channels, 8–96 kHz, unsigned 8-bit or signed little-endian 16/24/32-bit uncompressed PCM. Window 250–10000 ms, ordered low/high crest thresholds 0–60 dB, RMS floor −100..−10 dBFS. Standard library only, no network, installs or writes.
