---
name: local-pcm-slot-assembly
description: Assemble explicitly authorized local 16-bit PCM WAV clips at declared integer sample-frame offsets with zero padding, exact byte preservation, and rejection of overlapping or oversize slots. Use to make a fixed-duration narration or effects track from approved existing clips without synthesis, retiming, mixing, or trimming.
---

# Exact PCM slot assembly

Use only approved existing clips in one explicit local directory. Declare output frame count, sample rate, channels and nonoverlapping slots in a bounded JSON object. All start/end values are **integer sample frames**, not seconds; end is exclusive. Each clip starts at its slot start, is included whole, and must fit. Unused slot space and all other gaps are digital zero. All clips must already be uncompressed 16-bit PCM WAV with the declared sample rate and channel count.

```json
{"sample_rate":24000,"channels":1,"total_frames":48000,"slots":[
  {"file":"first.wav","start":0,"end":24000},
  {"file":"second.wav","start":30000,"end":48000}
]}
```

```sh
python scripts/assemble.py --root ./approved-clips < slots.json > new-track.wav
```

The helper reads a bounded manifest from stdin, accepts 1–64 distinct regular WAV basenames (no directory traversal or symlinks), 8–48 kHz, one or two channels, up to 120 seconds output, and no more than 24 MiB aggregate input. It emits a complete WAV to stdout only after checking every input, all slot boundaries, exact PCM payload preservation and zero gaps. A failure returns no media bytes. Save to an explicitly new local path; the shell is responsible for redirection and must not overwrite an existing file or any input. No synthesis, resampling, time compression, fade, loudness normalization, gain, trimming, network, or automatic publishing. This is a sample-alignment utility, not a speech intelligibility, licensing, music or final-quality check.

```sh
python -B -m unittest discover -s scripts -p test_assemble.py -v
```
