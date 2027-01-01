---
name: local-audio-peak-headroom-window-review
description: Report per-channel, per-window discrete PCM peak headroom relative to an explicit target dBFS and minimum margin in one authorized local WAV. Use for offline localized sample-level headroom diagnostics, not true-peak, clipping diagnosis, loudness, mastering, or gain edits.
---

# Local audio peak headroom window review

Choose one explicitly authorized local PCM WAV, nonoverlapping window length, target discrete peak dBFS and minimum desired headroom relative to that declared target. The target and margin are task-specific (not a universal platform or mastering requirement).

```sh
python scripts/review.py --root ./authorized-audio --wave final.wav \
  --window-ms 500 --target-peak-dbfs -3 --min-headroom-db 1
```

For each channel and window, including the final partial window, take the largest absolute discrete integer PCM sample normalized to digital full scale. Peak dBFS is 20 log10(peak). Headroom to target is target dBFS minus measured peak dBFS, so a negative margin means the declared target is exceeded; a positive margin can still be below the requested minimum. Flag only if headroom is strictly less than the declared minimum; equality does not flag. Exact zero has no finite peak dBFS or margin: both JSON fields are null with an explicit unbounded-from-zero indicator, no flag. An entirely zero file returns review rather than claiming suitable headroom.

Inspect localized flag times and each channel's minimum finite headroom. This is distinct from aggregate level/peak review or interchannel balance: it localizes target-relative discrete peak margins through time, independently for each channel. It does not estimate intersample true peak, actual clipping, perceived loudness, dynamic range, overload upstream, suitability, or safe mastering level. Do not limit, normalize, attenuate, repair, remap, transcode, edit or publish.

Exit 0 = at least one nonzero channel-window and no declared flags; exit 1 = review local flags or entirely zero file; exit 2 = invalid/unavailable. JSON stdout only. Safe POSIX no-follow root-relative regular-file opens. Limits: 128 MiB, 600 seconds, 32 million interleaved samples, 2400 windows, 1–8 channels, 8–96 kHz, unsigned 8-bit or signed little-endian 16/24/32-bit uncompressed PCM. Window 250–10000 ms; target −80..0 dBFS; required margin 0..60 dB. Standard library only, no writes, network or installs.
