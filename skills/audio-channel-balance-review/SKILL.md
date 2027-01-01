---
name: audio-channel-balance-review
description: Review relative per-window channel RMS and discrete sample-peak spread in an explicitly authorized local multichannel PCM WAV. Use for offline interchannel level diagnostics with declared thresholds and quiet-window handling, not stereo imaging, perceived loudness, mixing or audio edits.
---

# Audio channel balance review

Use on one explicitly authorized multichannel PCM WAV. Choose the task's maximum relative RMS spread and peak spread in dB, activity floor in dBFS, and nonoverlapping analysis window length. A flagged channel difference may be intentional (different microphone, track, stereo mix or surrounding audio); report it without deciding sound quality or changing the recording.

Run this standard-library-only helper:

```sh
python scripts/review.py --root ./authorized-audio --wave final.wav \
  --window-ms 1000 --max-rms-spread-db 3 --max-peak-spread-db 6 \
  --activity-floor-dbfs -60
```

These threshold numbers are examples, not a default mixing objective. For each channel/window, RMS is the square root of mean squared signed PCM samples normalized to digital full scale; peak is largest absolute discrete sample. For each measurement separately, relative spread is 20 log10(maximum/minimum channel amplitude). A window is active only if its loudest channel reaches the declared activity floor. Inactive measurements cannot flag imbalance. If active and any channel is exactly zero, the spread is unbounded: JSON spread is null, with explicit zero-channel count and unbounded flag. A finite spread flags only if strictly greater than the declared threshold. A perfectly quiet file or one entirely below the activity floor returns review rather than claiming balance.

Retain the partial final window. Inspect flagged times and per-channel levels; whole-file aggregate spread is a supplementary comparison and must not replace the moving-window findings. This is not phase, correlation, stereo width, LUFS, true peak, clipping detection, pronunciation, musical quality or perceived balance. No automatic normalization, filtering, gain, remapping, conversion, editing or publication.

Exit 0 = completed with no flagged windows; exit 1 = review threshold flag or entirely inactive audio; exit 2 = invalid/unavailable. JSON goes to stdout, no external writes. Safe POSIX no-follow root-relative regular-file opens are required. Limits: 128 MiB, 600 seconds, 32 million interleaved samples, 2400 windows, 2–8 channels, 8–96 kHz, uncompressed unsigned 8-bit or signed little-endian 16/24/32-bit PCM. Window 250–10000 ms; spread thresholds .1–60 dB; activity floor −100..−10 dBFS. No network or additional packages.
