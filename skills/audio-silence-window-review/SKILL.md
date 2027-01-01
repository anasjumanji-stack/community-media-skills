---
name: audio-silence-window-review
description: Review leading, internal, and trailing quiet intervals of one explicitly selected local PCM WAV using a declared RMS dBFS threshold and analysis window. Use for offline audio timing and silence QA, not speech transcription, pronunciation verification, source or music rights, or editing.
---

# Audio silence window review

Use on the explicitly authorized WAV actually intended for review. Obtain the RMS threshold in dBFS, analysis window in milliseconds, and minimum internal quiet interval worth flagging from the task's criteria. Do not infer that all silence is unwanted: pauses can be intentional.

1. Choose the authorized local project root and the exact relative PCM WAV path.
2. Run the standard-library Python helper:

   ```bash
   python scripts/review.py --root ./authorized-audio --wave final.wav \
     --threshold-dbfs -45 --window-ms 20 --min-gap-ms 400
   ```

3. Inspect the report. Analysis uses nonoverlapping PCM windows of the nearest whole number of sample frames and computes RMS relative to full scale separately for each channel. A window is quiet only when **every** channel has RMS at or below the declared threshold. The last partial window is retained. Contiguous quiet windows form intervals. Leading quiet duration is before the first active window; trailing quiet duration is after the last active window; only intervals between active windows are internal. An entirely quiet file is reported separately, with no invented onset.
4. Onset and quiet boundaries are **window-resolution estimates**, not exact syllable, sample-level speech, cut-point, or timing-of-pronunciation annotations. Review interval locations and compare them to the original intended edit or recording; use authorized playback if needed. A gap, low RMS, or no flagged gap cannot establish pronunciation, recitation fidelity, language, completeness, absence of music/noise, rights, or audio quality. No automatic trimming, gain adjustment, resampling or source replacement.

The helper reports all internal intervals and whether they meet the declared minimum. Exit 0 = completed with no flagged internal interval (leading/trailing durations still require review); exit 1 = review flagged internal intervals or an entirely quiet file; exit 2 = invalid/unavailable. It reads one regular PCM WAV, no network or writes. It requires safe POSIX no-follow directory-relative opens; if unavailable, leave the result pending. Limits: 128 MiB input, 600 seconds, 32 million interleaved samples, 20,000 analysis windows, 1–8 channels, 8–96 kHz, unsigned 8-bit or signed little-endian 16/24/32-bit PCM, threshold −100 to −1 dBFS, window 10–1000 ms. No installs.
