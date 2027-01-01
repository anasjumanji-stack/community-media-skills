---
name: local-audio-reference-sample-coverage-review
description: Verify exact PCM sample-frame coverage of an explicitly reviewed reference WAV range at a declared fixed offset in an authorized candidate WAV, reporting matching/missing/different frames and first mismatch. Use for local source-range integrity without alignment search, lossy equivalence, rights or audio edits.
---

# Local audio reference sample coverage review

Use two explicitly authorized local integer PCM WAVs. Obtain the exact reviewed reference frame interval and exact expected start offset in the candidate from the intended edit or existing evidence. Do not infer the reference range, search for a match, guess an offset or accept an approximate correlation as exact coverage.

```sh
python scripts/review.py --root ./authorized-audio \
  --reference approved_source.wav --candidate selected_excerpt.wav \
  --reference-start-frame 8162400 --reference-end-frame-exclusive 10598400 \
  --candidate-start-frame 0 --chunk-frames 16000
```

All coordinates are zero-based interleaved sample-frame indices, half-open reference interval, not bytes or seconds. Reference and candidate sample rate, integer sample width and channel count must match. An incompatible format is reported without comparing bytes; no resampling or channel conversion. At fixed offsets, stream the entire reference interval and the available candidate interval, compare every whole PCM frame exactly, count identical and different frames, and report any candidate frames missing beyond its file length. Frame-count and digest summaries include the full requested reference range and only the compared candidate range. A short candidate whose shared prefix matches necessarily fails full coverage, with first absent frame reported. Leading/trailing candidate frames outside selection are reported but not analyzed.

This is different from whole-file chunk comparison: the intended reviewed source interval need not start at frame zero, and candidate can contain extra audio outside its expected selection. An exact complete match means that selected PCM interval is present at the declared offset, not that other audio is absent, that the selected excerpt itself has correct wording or legal rights, that a lossy encode is perceptually equivalent, or that a public upload succeeded. A digest mismatch can arise from any sample change or conversion and is not proof of missing recitation. Do not reconstruct, retime, align, transcode, filter, repair, replace, edit or publish either file. Verify separate rights, exact cue boundaries and actual output timing when relevant.

Exit 0 = full selected PCM frame coverage exactly matched; exit 1 = format mismatch, shorter candidate or exact frame mismatch; exit 2 = invalid/unavailable. JSON stdout only. Safe POSIX no-follow root-relative regular files and little-endian host. Per file: 128 MiB, 600 sec, 32 million interleaved samples, 1–8 channels, 8–96 kHz, uncompressed unsigned 8-bit or signed 16/24/32-bit PCM. Fixed read chunks 64–65536 frames, ≤8192 selected chunks. Standard library only; no network, installs or writes.
