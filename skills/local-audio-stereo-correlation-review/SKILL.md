---
name: local-audio-stereo-correlation-review
description: Report fixed zero-lag normalized mean-centered interchannel correlation per window for one explicitly authorized stereo PCM WAV. Treat quiet or constant channels as unassessable; use for offline relationship diagnostics, not delay estimation, stereo quality, mono-compatibility certification, polarity fixes, or editing.
---

# Local stereo correlation review

Use only for one explicitly authorized WAV with exactly two PCM channels. Declare the minimum desired zero-lag coefficient, analysis window and AC activity floor. These thresholds depend on the actual recording and do not establish audio quality or a universal stereo standard.

```sh
python scripts/review.py --root ./authorized-audio --wave stereo.wav \
  --window-ms 1000 --minimum-correlation -0.25 --ac-activity-floor-dbfs -55
```

For each nonoverlapping window (including the final partial window), subtract the mean separately from each channel. Compute the zero-lag normalized cross-product of the centered samples: sum of products divided by the square root of the product of sums of squared centered samples. This is Pearson correlation at **fixed zero lag**, bounded −1..1. AC RMS uses the same mean-centered values relative to digital full scale. A window is unassessable if either centered variance is exactly zero or either channel's AC RMS falls below the declared activity floor. JSON correlation is null in these windows, not zero. The report includes counts and reason. A coefficient strictly less than the requested threshold flags; assessable equal values do not flag.

Positive, near-zero or negative correlation describes only the selected window and lag. A negative coefficient does not by itself establish reversed wiring or mono incompatibility; independent sources, intentional stereo effects, or relative timing can affect it. Do not infer any phase angle or offset, polarity error, perceptual imaging, loudness, source identity, or cause from the number. Verify actual intended recording and authorized playback if needed. Never remap, shift, mix, invert, normalize, filter or edit audio.

Exit 0 = completed with at least one assessable window and no threshold flags; exit 1 = review one or more flags or no assessable windows; exit 2 = invalid/unavailable (including mono or more than two channels). JSON stdout only. Safe POSIX no-follow root-relative regular-file opens. Limits: 128 MiB, 600 seconds, 32 million interleaved samples, 2400 windows, exactly two channels, 8–96 kHz, unsigned 8-bit or signed little-endian 16/24/32-bit uncompressed PCM. Window 250–10000 ms, threshold −1..1, AC activity floor −100..−10 dBFS. Standard library only; no network, installs or writes.
