---
name: audio-window-drift-review
description: Compare explicitly selected short windows of two authorized local PCM WAVs by signed normalized waveform correlation over a bounded lag search and flag inconsistent timing offsets. Use for offline coarse alignment review, not full-track equivalence, pronunciation, transcription, mastering, or editing.
---

# Audio window drift review

Use only when comparing two explicitly authorized local PCM WAVs intended to contain corresponding audio. Obtain the selected **reference-window start times**, window duration, permitted local lag, minimum signed correlation, permitted lag spread, and permitted total duration difference from the task. Two to five increasing non-overlapping reference windows are required. Select informative audio rather than known silent or constant sections; include early and late material where drift matters.

Run the standard-library local helper. Example thresholds are illustrative, not universal:

```bash
python scripts/review.py --root ./authorized-project \
  --reference reference.wav --candidate candidate.wav --times 0.5 2.0 4.0 \
  --window-ms 300 --max-lag-ms 150 --min-correlation 0.90 \
  --max-drift-ms 10 --max-duration-delta-ms 250
```

- Both files must have the same PCM sample rate, sample width, and channel count. The helper does not resample, mix, normalize, or edit either source file. It averages short blocks **only in memory for analysis** to approximately 800 Hz and searches discrete block lags; reported offsets and correlation are coarse measurements, not sample-exact alignment.
- **Positive lag** means the corresponding candidate window occurs later than its reference start. Each channel is centered separately; normalized signed waveform correlation is combined without averaging channels together. Constant/nearly constant windows lack usable variance. Inverted polarity is not a positive match. Two peaks separated by more than two analysis blocks, both meeting the minimum correlation and within 0.005 correlation of each other, are ambiguous, and a best match at the permitted search edge needs review rather than extrapolation.
- Inspect individual window results and the spread of reliable lags. A consistent positive lag and a longer file can be compatible with extra leading/trailing samples, but do not identify where the duration difference occurs from these measurements alone. A lag spread is evidence of inconsistent measured offset across selected windows, not proof of clock drift, time stretching, edit type, or cause.
- Low correlation, ambiguous/uninformative windows, a search-edge match, excessive lag spread, or declared duration difference require review. Selected windows cannot establish whole-track identity, intact words, completeness, pronunciation, language, absence of music, rights, or release status. Never repair or shift the source based solely on this report.

Exit 0 = selected-window checks meet the declared criteria; exit 1 = review; exit 2 = invalid/unsupported/unavailable. The helper reads only the two explicit local regular WAVs using safe POSIX no-follow opens, verifies declared format and last frame readability, caps each file at 128 MiB, 600 seconds and 32 million interleaved samples, uses 1–4 channels, 8–96 kHz, PCM widths 8/16/24/32 bits, windows 100–1000 ms, lag search 0–250 ms, and a ten-million compared-sample correlation-work budget. No network, installs, uploads, video/audio writes, or publisher actions.
