---
name: local-audio-band-energy-screen
description: Compare explicitly declared groups of representative-frequency Goertzel power proxies in short authorized local PCM WAV windows using bounded standard-library computation. Use for limited offline frequency-probe diagnostics, not complete spectral energy, voice/music recognition, commercial judgments, or audio edits.
---

# Local audio band energy screen

Select a short explicit segment of one authorized integer PCM WAV. Choose exact sample-frame start, analysis length and window length, two to six named groups of representative frequencies, and mean-centered AC RMS activity floor. Frequencies are user-declared probes rather than automatically chosen bands.

```sh
python scripts/review.py --root ./authorized-audio --wave final.wav \
  --start-frame 0 --analysis-frames 16000 --window-frames 4000 \
  --group Low:125,250,400 --group Mid:800,1200,1600 \
  --group Upper:2600,3200 --ac-activity-floor-dbfs -55
```

For each channel/window, subtract the arithmetic mean and normalize by digital full scale. Apply a Hann taper, then a bounded Goertzel recurrence at each exact declared probe frequency. Report 4 times the squared coherent-amplitude expression divided by squared Hann weight sum, a relative power-like probe proxy. Each group reports the mean of its representative probe powers, not the sum of a physical frequency band. The highest group mean, share of total group-mean proxies, and relative dB to the highest group are comparisons only. Using group means avoids automatically rewarding groups with more probes, but probe choices and spectral leakage still affect every result.

A partial last window is retained; it is unassessable if fewer than 256 frames or fewer than two cycles of any declared probe would fit. A channel-window with zero mean-centered AC RMS or below the declared floor is unassessable. A window with no positive probe proxy is also unassessable. These are not calibrated power spectral density, integrated frequency bands, FFT energy, pitch, speech clarity, voice identity, music/content recognition, loudness, production-quality or commercial claims. Nearby probes can overlap through taper leakage. Do not claim that the highest group contains all or most actual sound energy. Compare only the same declared probe groups and window settings; use authorized playback for intended content if appropriate. No equalization, filtering, retiming, editing or publication.

Exit 0 = at least one assessable channel-window; exit 1 = none assessable; exit 2 = invalid/unavailable. JSON stdout only. Safe POSIX no-follow root-relative regular-file opens. WAV limits 128 MiB, 600 sec, 32 million interleaved samples, 1–8 channels, 8–96 kHz, unsigned 8-bit or signed little-endian 16/24/32-bit uncompressed PCM. Selected 256–65536 frames, window 256–8192 frames, ≤32 windows. Two to six unique ASCII group names, one to eight unique frequencies per group, ≤24 total, 20–40000 Hz below actual Nyquist and at least two cycles per full window. Mean-centered RMS floor −100..−10 dBFS. Maximum four million recurrence sample-probe steps across channels. Standard library only; no network, installs, writes or modifications.
