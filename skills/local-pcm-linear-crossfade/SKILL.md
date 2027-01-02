---
name: local-pcm-linear-crossfade
description: Join two authorized local 16-bit PCM WAV clips with an explicit integer-frame linear overlap, exact unchanged nonoverlap samples, and bounded convex mixing. Use for an approved splice that does not require resampling or gain outside the overlap.
---

# Local PCM linear crossfade

Use only existing media whose editing is authorized. The helper reads two distinct WAV basenames in one explicitly authorized local directory. Both must be uncompressed signed 16-bit PCM with equal sample rates (8–48 kHz) and channel counts (mono or stereo). The overlap is an integer number of sample frames, at least 2 and no more than either clip or five seconds. Inputs and output are limited to 120 seconds each. Input files may not exceed 24 MiB each. Files must be regular, not symlinks.

For overlap length N, the sample on overlap frame i is the nearest integer to (left × (N−1−i) + right × i)/(N−1), ties away from zero. The first overlap frame is exactly the left clip's corresponding frame, and the last exactly the right clip's. All channels share the same gains. The convex sum remains in the signed 16-bit range without a limiter. All nonoverlap PCM samples are copied byte-for-byte. Output length is left frames + right frames − overlap frames.

```sh
set -C
python scripts/crossfade.py --root ./approved-clips --left first.wav --right second.wav --overlap 480 > new-splice.wav
```

Use a new output path only. Shell redirection can create an empty file on failure; the script does not modify inputs and emits binary WAV only after validation and decoded-output verification. No content is uploaded. No synthesis, resampling, timing restoration, noise removal, normalization, music reconstruction, or equal-power mixing. Linear gains can lower perceived level or cancel opposite-phase material. Listen to the actual result and review the cut; a valid splice does not establish audible transparency, permission, or suitability.

The implementation is independently authored using Python standard-library modules only.

```sh
python -B -m unittest discover -s scripts -p test_crossfade.py -v
```
