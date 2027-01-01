---
name: local-audio-near-rail-run-review
description: Identify bounded consecutive absolute PCM sample runs at or above a declared percent-of-full-scale threshold per channel in one explicitly authorized local WAV. Use for offline sustained near-rail sample diagnostics, not zero-dropout, aggregate peak/DC rail fractions, actual clipping diagnosis or correction.
---

# Local audio near-rail run review

Choose one explicitly authorized local integer PCM WAV, absolute amplitude threshold in percent of digital full scale, and minimum continuous per-channel sample count. These diagnostic thresholds depend on the recording's intended characteristics.

```sh
python scripts/review.py --root ./authorized-audio --wave final.wav \
  --absolute-threshold-percent-fs 98 --min-consecutive-samples 8
```

The exact threshold code is the ceiling of the declared percentage times digital full scale divided by 100. Scan each channel independently for maximal consecutive samples whose absolute centered PCM value is at or above that code. Consecutive positive and negative threshold samples remain in the same run; a sub-threshold sample ends it. Runs survive read-chunk boundaries and file end. A run qualifies if it meets or exceeds the declared consecutive-sample minimum. Report channel, exact start/end frame coordinates, sample count, duration, peak absolute code/fraction and positive/negative counts. Per-channel summary includes all threshold samples/time, all runs, qualifying runs/total time, maximum run length/time, and maximum qualifying run length/time. The aggregate maximum across channels is not a sum of durations across simultaneous channels.

Digital full-scale magnitude is 2^(bits−1), with centered unsigned 8-bit code 128 as zero. At 100%, the signed minimum code reaches full-scale magnitude but the positive rail is one code smaller; a 100% threshold therefore excludes that positive rail. This is intentional mathematical thresholding, not an exact positive-and-negative rail detector. Use carefully chosen thresholds rather than assuming a universal clipping boundary.

A near-rail run may reflect intentional waveform characteristics or processing. It does not demonstrate actual analog or upstream clipping, intersample overs, audible issues, gain history or a specific cause. This tool localizes consecutive high-amplitude sample runs, distinct from aggregate peak/headroom, exact rail/DC fractions, and exact-zero sample-dropout diagnostics. Never correct clipping, de-clip, limit, attenuate, normalize, filter, edit or publish the audio.

Exit 0 = analysis completed without qualifying runs; exit 1 = review qualifying runs; exit 2 = invalid/unavailable. JSON stdout only. Safe POSIX no-follow root-relative regular-file opens. WAV bounds: 128 MiB, 600 seconds, 32 million interleaved samples, 1–8 channels, 8–96 kHz, unsigned 8-bit or signed little-endian 16/24/32-bit uncompressed PCM. Threshold 50–100% FS, minimum 1–960000 consecutive samples, at most 20000 reported qualifying runs. Standard library only; no network, installs or writes.
