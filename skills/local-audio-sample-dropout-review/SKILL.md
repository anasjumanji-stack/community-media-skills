---
name: local-audio-sample-dropout-review
description: Identify contiguous exact digital-zero PCM sample runs per channel in an explicitly authorized local WAV, using a declared minimum duration and explicit intentional-silence frame intervals. Use for offline possible sample-dropout diagnostics, not RMS silence, confirmed dropout, noise/quality analysis or repair.
---

# Local audio sample dropout review

Choose one explicitly authorized local integer PCM WAV, a minimum continuous exact-zero run duration, and the known intended silence intervals. Digital zero is code 128 in unsigned 8-bit PCM, signed code zero in signed 16/24/32-bit PCM. This differs from quiet samples or amplitude-window silence. Exact zero is not proof of dropout and may be intentional.

The intention declaration is required. If there are no known declared silence intervals, use the explicit no-declaration switch (which does not assert that all silence is unintended):

```sh
python scripts/review.py --root ./authorized-audio --wave final.wav \
  --min-zero-run-ms 100 --no-intentional-silence-declared
```

If intended intervals are known, supply one or more `--intentional-silence CHANNEL:START_FRAME:END_FRAME_EXCLUSIVE`, with channel 1-based or 0 for all channels:

```sh
python scripts/review.py --root ./authorized-audio --wave final.wav \
  --min-zero-run-ms 100 --intentional-silence 0:0:24000 \
  --intentional-silence 2:96000:120000
```

Frame indices are exact half-open sample-frame coordinates (not byte indices or seconds). Obtain them from the intended editing plan; do not invent a declaration to avoid flags. Overlapping and touching declarations merge independently per channel. Scan each channel for maximal contiguous exact-zero sample runs, retaining runs that meet or exceed the minimum duration. Runs are preserved across read chunks and to file end. Each retained run reports full/partial/undeclared coverage and uncovered contiguous sub-runs that individually meet the minimum; a run flags only if an uncovered sub-run qualifies. A long partly declared run whose remaining sub-runs are all shorter than the threshold does not flag. Declarations are supplied intent, not verified actual sound or authorization to modify audio.

No claim of actual dropout, missing source material, perceived silence, rights violation, audio degradation, or cause follows from exact-zero data alone. A lossy waveform or analog silence may not be exactly zero. Compare flagged locations against the intended recording and authorized playback if needed. Never repair, fill, interpolate, trim, filter, normalize, edit or publish audio.

Exit 0 = completed, no qualifying uncovered run; exit 1 = review qualifying uncovered run(s); exit 2 = invalid/unavailable. JSON stdout only. Safe POSIX no-follow root-relative regular-file opens. Limits: 128 MiB, 600 seconds, 32 million interleaved samples, 1–8 channels, 8–96 kHz, unsigned 8-bit or signed little-endian 16/24/32-bit PCM, minimum 1–60000 ms, up to 128 declarations and 20,000 reported qualifying runs/sub-runs. Standard library only, no network, installs, or writes.
