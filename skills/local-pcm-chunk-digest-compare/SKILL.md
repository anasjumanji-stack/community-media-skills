---
name: local-pcm-chunk-digest-compare
description: Compare exact PCM frame bytes from two explicitly authorized local same-format WAVs using fixed frame-chunk SHA-256 digests, reporting first differing frame and format/length mismatch. Use for offline frame-zero integrity diagnostics, not timing alignment, approximate waveform equivalence, or audio modification.
---

# Local PCM chunk digest compare

Choose two explicit authorized local integer PCM WAVs under the supplied root, and declare a fixed number of sample frames per chunk. Do not compare unrelated private files, infer equivalence of content from metadata, or search for a better alignment.

```sh
python scripts/compare.py --root ./authorized-audio --left original.wav \
  --right candidate.wav --chunk-frames 16000
```

The comparator checks unsigned 8-bit or signed little-endian 16/24/32-bit uncompressed PCM frame format: channel count, sample width and sample rate. If any differ, it reports a format/shape mismatch and performs no chunk comparison. In a same-format pair, compare both files from frame zero using exactly the specified frame chunks, retaining each final partial chunk. Each chunk reports frame counts and SHA-256 over the exact bytes read for that chunk, and byte comparison determines equality. An absent chunk on one side has null digest. Whole PCM digests are supplementary, not a substitute for per-chunk localization.

If the PCM frame counts differ, the report explicitly marks shape mismatch, compares the common prefix without stretching or padding, and reports the first differing common frame or the first absent-frame boundary if the shared prefix is identical. The first differing frame index is zero-based and refers to the first whole interleaved sample frame whose bytes differ (or which is missing); the corresponding seconds are derived only for same sample rate. No first difference is invented when incompatible formats prevent comparison.

WAV headers, ancillary metadata, and declared speaker layout are not byte-compared. This is exact PCM sample-byte integrity at original frame-zero positions, not alignment search, approximate tolerance, waveform/correlation drift, content rights, perceptual identity, true peak, or quality certification. Never trim, resample, align, modify, repair, replace, transcode or publish either source.

Exit 0 = exact same-format, equal-frame-count PCM match; exit 1 = PCM byte, frame-count or format mismatch; exit 2 = invalid/unavailable. JSON stdout only. Safe POSIX no-follow root-relative regular-file opens and little-endian host for exact raw PCM byte semantics. Per file: 128 MiB, 600 seconds, 32 million interleaved samples, 1–8 channels, 8–96 kHz, uncompressed integer PCM widths 1–4 bytes. Chunk size 64–65536 frames, at most 8192 chunks across the longer file. Standard library only; no writes, network or installs.
