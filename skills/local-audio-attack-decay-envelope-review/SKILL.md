---
name: local-audio-attack-decay-envelope-review
description: Report per-channel coarse RMS rise and fall threshold-crossing durations inside an explicitly selected local PCM WAV cue span, with unobserved crossings unavailable. Use for offline envelope timing diagnostics, not ADSR parameter estimation, exact onset, editing, or quality judgment.
---

# Local audio attack/decay envelope review

Use a single explicitly authorized integer PCM WAV. Choose the cue's exact sample-frame start and exclusive end, nonoverlapping RMS analysis window, and lower/upper absolute RMS thresholds. Do not infer the cue or select thresholds solely to produce a preferred result.

```sh
python scripts/review.py --root ./authorized-audio --wave final.wav \
  --cue-start-frame 0 --cue-end-frame-exclusive 24000 \
  --window-ms 20 --low-rms-dbfs -35 --high-rms-dbfs -12
```

For each channel calculate unweighted RMS within each cue-local analysis window, retaining the partial end window. The tool looks for the first completed observed rise and fall sequence independently:

- Rise starts when adjacent RMS windows cross upward from below the low threshold to at/above it, then finishes at an observed upward crossing of the high threshold. Falling below low before reaching high resets the candidate.
- Fall begins when adjacent windows cross downward from at/above high to below it, then finishes at an observed crossing from above low to at/below low. Rebounding to high before reaching low resets the candidate.
- The start of the cue is not invented as a crossing. A cue starting above a threshold can lack a rise even if a subsequent fall is observed. True digital-zero RMS behaves as negative infinity internally (JSON null).
- A crossing time is the start of the new analysis window; if both thresholds cross during the same window the estimated duration is zero at that resolution, not proof of instantaneous attack or decay. If no complete observed sequence exists, return unavailable rather than estimating.

These are coarse absolute-threshold envelope timings for the declared cue, not adjacent RMS discontinuity magnitude, transient peak spacing, onset or note recognition, ADSR synthesis parameters, pronunciation, perceived decay or audio quality. Confirm timing against the intended edit and authorized playback if useful. Never change gain, timing, envelope, filtering, source, or publication.

Exit 0 = both sequences observed for every channel; exit 1 = at least one channel's rise or fall unavailable; exit 2 = invalid/unavailable input. JSON stdout only. Safe POSIX no-follow root-relative regular-file opens. WAV limits: 128 MiB, 600 seconds, 32 million interleaved samples, 1–8 channels, 8–96 kHz, unsigned 8-bit or signed little-endian 16/24/32-bit uncompressed PCM. Cue ≤120 seconds and ≤2400 windows, window 10–500 ms, low −100..−0.5 dBFS, high −99..0 dBFS at least 0.5 dB higher. Standard library only; no network, writes or installs.
