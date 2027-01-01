---
name: audio-peak-loudness-review
description: Review per-channel sample peak, unweighted RMS dBFS, exact digital-rail sample counts, and DC offset in one explicitly selected local PCM WAV against user-declared thresholds. Use for offline level QA, not LUFS, true peak, perceived loudness, mastering, or audio modification.
---

# Audio peak and level review

Use on the explicitly authorized PCM WAV intended for review. Obtain the task's maximum sample peak, permitted minimum and maximum unweighted RMS, maximum exact digital-rail sample count per channel, and maximum absolute DC offset as a fraction of full scale. Do not assume a platform loudness target or convert it to RMS without evidence.

Run the standard-library Python helper. Supply all thresholds explicitly; the values here are merely an example:

```bash
python scripts/review.py --root ./authorized-audio --wave final.wav \
  --max-peak-dbfs -1 --min-rms-dbfs -35 --max-rms-dbfs -10 \
  --max-clipped-samples 0 --max-abs-dc 0.02
```

Interpret each channel independently:

- **Sample peak dBFS** derives from the largest absolute discrete PCM sample relative to full scale. It is not interpolated or oversampled true peak; it cannot exclude intersample overs.
- **RMS dBFS** is the unweighted root-mean-square of all samples in that channel, including quiet intervals. It is not LUFS, perceived loudness, dynamic-range analysis, or a content-quality judgment. Silence has linear value zero and dBFS `null` (negative infinity).
- **Clipped-sample count** here means an exact minimum/maximum representable PCM code (digital-rail hit), including the asymmetric signed PCM positive and negative rails. Such hits warrant inspection; their presence or absence alone cannot prove or disprove upstream clipping, analog distortion, or intersample overload.
- **DC offset** is the signed sample mean normalized to full scale. The comparison uses its absolute magnitude, not a perceptual or medical criterion.

Report each threshold flag; do not average channels together or present a pass as mastering, certification or proof of suitable sound. Check actual playback and any required platform-specific standards separately. Never trim silence, limit peaks, normalize, change gain, filter DC, transcode, replace source, or publish as part of this skill.

Exit 0: analysis completed without a declared threshold exceedance. Exit 1: review one or more flags. Exit 2: invalid or unavailable. The helper reads exactly one local regular PCM WAV and writes JSON to stdout; it uses no dependencies beyond Python's standard library. Safe POSIX no-follow file opens are required. No network, installs, external writes or source edits. Limits: 128 MiB file, 600 seconds, 32 million interleaved samples, 1–8 channels, 8–96 kHz, unsigned 8-bit or signed little-endian 16/24/32-bit PCM.
