---
name: local-pcm-hard-splice-review
description: Inspect an explicitly planned hard join between two authorized local PCM WAV clips and rank nearby integer-frame cut pairs by worst-channel sample step and slope discontinuity. Use for reviewing potential edit clicks without changing any audio or inferring an edit.
---

# Inspect a planned PCM hard splice

Use only authorized existing PCM WAV clips and an explicitly planned edit. Both clips must have the same sample rate (8–48 kHz), mono/stereo channel count, and signed 16-bit uncompressed PCM encoding. End is the exclusive frame index on the left clip; start is the inclusive frame index on the right. Each side must supply two valid neighboring frames. Choose an explicit nearby search radius (0–128 frames) and result count (1–10). All frame indices are in source-native sample frames, not seconds or interleaved sample indices.

```sh
python scripts/review.py --root ./approved-clips --left first.wav --right next.wav \
  --left-end 24000 --right-start 1200 --radius 32 --limit 5
```

The JSON receipt describes the requested join and ranks allowed nearby pairs. For each channel, let u,v be the two final retained left samples and x,y the first two retained right samples. The proposed join step is x−v; slope discontinuity proxy is max(|(x−v)−(v−u)|, |(y−x)−(x−v)|). Rank lexicographically by worst absolute join step over channels, worst slope proxy over channels, total absolute frame displacement, then coordinates. No channel averaging can hide a large step. Search respects actual clip boundaries and includes the requested pair. The maximum search is 257×257 pairs. Offsets and source indices allow independent review.

This is a narrow sample-domain diagnostic, not a click detector, audible-quality judgment, loudness, phase-alignment guarantee or automatic editing decision. Low values do not guarantee an inaudible join, and shifting the cut can remove or add speech, disturb timing or alter meaning. Listen to the proposed edit and retain approved content/timing. No candidate is automatically applied. If hard cuts are unsuitable, review an explicitly authorized transition separately.

The helper reads only two explicitly named regular WAV basenames, no symlinks or traversal, 24 MiB and 120 seconds per input. Stdlib only. It performs no writes, media synthesis, resampling, normalization, mixing, trimming, network or publication. Exit 0 JSON review (regardless of discontinuity); exit 2 invalid/unsupported input.

```sh
python -B -m unittest discover -s scripts -p test_review.py -v
```
