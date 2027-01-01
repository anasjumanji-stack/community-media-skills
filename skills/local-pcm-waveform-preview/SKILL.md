---
name: local-pcm-waveform-preview
description: Create a no-clobber local PNG of measured per-channel PCM min/max sample envelopes for an explicit frame span and fixed bounded bins, with digital-zero line and labeled time range. Use for offline authorized waveform inspection, not perceptual silence, waveform interpolation, quality judgments or audio edits.
---

# Local PCM waveform preview

Choose one explicitly authorized local integer PCM WAV, exact selected sample-frame start and exclusive end, fixed number of frames per bin, and explicit **new** relative PNG output location within the same authorized root. No directories are created; an existing output, symlink, unsupported filesystem or path traversal is refused.

```sh
python scripts/preview.py --root ./authorized-audio --wave final.wav \
  --start-frame 0 --end-frame-exclusive 48000 --bin-frames 120 \
  --output waveform-review.png
```

Read exact integer PCM sample codes within each fixed bin/channel, including final partial bin; draw the measured minimum-to-maximum vertical span on a digital-full-scale lane, with explicit digital-zero line. Each lane is scaled to the same signed full-scale magnitude; unsigned 8-bit is centered at 128. The PNG has a labeled channel number, exact frame interval, displayed seconds, sample rate, bin size and zero line. The JSON report includes measured bin frame intervals and min/max sample codes, actual PNG size and verified PNG digest. It is an envelope visualization, not interpolation or a claim of every visible waveform oscillation at this resolution. Equal-width graphical columns represent fixed-size frame bins except the last partial bin.

Do not treat the zero line or a narrow envelope as perceptual silence, detailed peak timing, pronunciation, spectral content, clipping, rights, loudness, or audio quality. Inspect the actual intended audio separately where authorized. This tool creates only the requested image; it does not trim, normalize, transcode, filter, edit or publish audio.

Exit 0 = PNG created and read back byte-identical; exit 2 = invalid/unavailable (failed output I/O may leave a partial newly created file; no overwrites are attempted). JSON stdout only. Safe POSIX no-follow root-relative regular-file reads, atomic no-clobber output create. WAV limits: 128 MiB, 600 seconds, 32 million interleaved samples, 1–8 channels, 8–96 kHz, unsigned 8-bit or signed little-endian 16/24/32-bit uncompressed PCM. Bin size 1–65536 frames, max 1600 bins. PNG encoding and bitmap labels are original standard-library code; no fonts, external assets, packages, network or public publication.
