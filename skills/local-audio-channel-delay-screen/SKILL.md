---
name: local-audio-channel-delay-screen
description: Screen a short explicitly selected local stereo PCM segment over a bounded fixed lag range using mean-centered normalized cross-correlation, quiet-channel rejection and competing-peak diagnostics. Use for offline candidate timing review, not whole-file alignment, polarity diagnosis or automatic correction.
---

# Local audio channel delay screen

Choose a short representative segment in one explicitly authorized exactly-two-channel integer PCM WAV. Declare the start frame, number of frames, symmetric search lag in sample frames, AC RMS floor, minimum acceptable absolute peak coefficient, ambiguity margin and minimum competitor separation. A segment has no assumed representativeness; the caller selects it.

```sh
python scripts/review.py --root ./authorized-audio --wave stereo.wav \
  --start-frame 0 --analysis-frames 12000 --max-lag-frames 64 \
  --ac-activity-floor-dbfs -55 --minimum-peak-absolute-correlation 0.65 \
  --ambiguity-margin 0.03 --ambiguity-separation-frames 3
```

For lag `k` compare left `L[i]` with right `R[i+k]`, using the same left range `max_lag <= i < N-max_lag` and equal number of paired frames for every lag. Means are removed separately from each paired slice; the normalized cross-product divides the centered cross-sum by the product of centered RMS norms. Zero centered variance or one slice below the declared AC RMS floor is unassessable and JSON correlation is null. Positive lag therefore means later right samples in the comparison, not an instruction to shift or correct anything.

Select the largest **absolute** coefficient among assessable lags; retain its signed coefficient. Exact ties prioritize smallest absolute lag, then signed lag. A competitor within the absolute peak margin and at least the declared separation from that best candidate flags ambiguity. A peak below the declared minimum or on the search boundary also flags review; no assessable lags flags review. This is not proof of a physical delay, polarity, phase error, wiring fault, source correspondence, whole-file alignment or mono compatibility. Periodicity, unrelated channels, effects, unrelated transients and short samples can produce misleading or multiple peaks. Boundary peaks do not establish what lies outside the search. Report the selected segment, full lag screen and competing candidates; use independent evidence and authorized playback before any decision. Never shift, resample, mix, invert, gain-adjust, filter, repair or publish audio.

Exit 0 = observed peak without the declared diagnostic flags; exit 1 = review ambiguity, low/boundary peak or no assessable lag; exit 2 = invalid/unavailable. JSON stdout only. Safe POSIX no-follow regular-file open under explicit root. WAV limits: 128 MiB, 600 seconds, 32 million interleaved samples, exactly two channels, 8–96 kHz, unsigned 8-bit or signed little-endian 16/24/32-bit PCM. Selected segment 512–24000 frames; lag 1–256 frames, at least 128 fixed-overlap frames, maximum six million pair comparisons. AC floor −100..−10 dBFS, minimum absolute coefficient 0..1, ambiguity margin 0.0001..0.5, separation 1..2×max lag. Standard library only; no edits, writes, network or installs.
