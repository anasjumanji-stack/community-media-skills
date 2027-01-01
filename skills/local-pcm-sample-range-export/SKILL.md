---
name: local-pcm-sample-range-export
description: Export an explicitly authorized, exact selected integer PCM frame range from one local classic PCM WAV to a new verified no-clobber WAV with identical sample rate, channel count and sample width. Use for precise reviewed range extraction, not gain changes, retiming, resampling, or source replacement.
---

# Local PCM sample range export

Use only when an exact local WAV frame interval and creation of a new WAV have been explicitly authorized. Establish the sample-frame coordinates from the intended edit/review evidence; do not guess cuts, reconstruct missing material, infer recitation boundaries, or infer publication permission.

```sh
python scripts/export.py --root ./authorized-audio --wave approved_source.wav \
  --start-frame 8162400 --end-frame-exclusive 10598400 \
  --output selected_excerpt.wav --authorize-exact-range-export
```

Coordinates are zero-based exact interleaved sample-frame indices, half-open [start,end), not bytes or seconds. The script checks that the range lies inside a classic little-endian RIFF integer PCM WAV, preflights the selected bytes and SHA-256, then creates an explicitly named new WAV atomically with no clobber. It copies the selected interleaved bytes unchanged and writes a fresh PCM container with the same sample rate, channel count and sample width. It opens the newly written data and checks numerical format, exact frame count and PCM digest against the selected reference. No gain, interpolation, resampling, trimming beyond the selected interval, remapping, compression, time stretching or source replacement occurs.

Classic PCM format tag 1 is required; extensible/layout-bearing, compressed, floating point, or other unsupported formats are refused to avoid silently discarding a nonstandard format definition. Ancillary WAV metadata, cues and headers are not preserved: this is exact selected PCM sample content in a new simple WAV container, not a byte-for-byte container copy. Original source remains unchanged. This is distinct from a read-only reference-coverage check; it intentionally creates only the new output that was explicitly requested. A digest match proves exact selected integer PCM bytes, not accuracy of the selected content, legal rights, perceived quality, or public permission.

Exit 0 = new output verified; exit 2 = invalid/unavailable (failed output I/O may leave a partial newly created file, never overwrite or remove an existing file). JSON stdout only. Safe POSIX no-follow root-relative reads/atomic exclusive output create, little-endian host. Input ≤128 MiB, 600 sec, 32 million interleaved samples, 1–8 channels, 8–96 kHz, uncompressed unsigned 8-bit or signed 16/24/32-bit classic PCM. Standard library only; no network, installs, automatic repair or publication.
