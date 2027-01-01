---
name: local-video-loudness-screen
description: Measure integrated loudness and an estimated true peak from the full single audio stream of one explicit authorized local MP4 using existing FFmpeg ebur128, and compare the reported values against user-declared thresholds. Use for offline level screening, not platform-compliance certification, normalization, mastering, or audio editing.
---

# Local video loudness screen

Use on the final explicitly authorized MP4. Obtain the allowed integrated loudness range in LUFS and maximum estimated true-peak level in dBTP from the task. Do not invent platform targets, or treat the result as a guarantee of a playback service's actual loudness behavior.

```bash
python scripts/review.py --root ./authorized-project --video final.mp4 \
  --min-integrated-lufs -24.0 --max-integrated-lufs -14.0 --max-true-peak-dbtp -1.0
```

The values are illustrative, not universal targets. The helper selects exactly one audio stream (if multiple streams exist, stop rather than guessing), uses existing FFmpeg's EBU R128 filter with true-peak measurement enabled, decodes the entire stream to the null sink, and parses its final actual integrated loudness and true-peak summary. It does not derive values from file metadata, nominal volume, sample peak, RMS, or a guessed platform setting. If the filter, measurement, completion marker or a single unambiguous final summary is unavailable, the check fails closed.

Interpret the values as reported by the installed FFmpeg build:

- Integrated loudness is the EBU R128 gated full-stream measurement reported as LUFS. Very quiet/no-gated-block output at the filter's −70 LUFS floor, or nonfinite output, is flagged as inconclusive rather than treated as a normal loudness level.
- Estimated true peak is the filter's oversampled estimate, reported by FFmpeg's true-peak summary as dBFS. Compare that reported estimate to the declared dBTP limit; it is not a calibrated external-meter certification.
- FFmpeg normally reports to one decimal place. Thresholds are restricted to that precision; comparisons use the reported numbers, not fictional extra precision. A borderline measurement is not proof of an exact metrological margin.

Report declared threshold flags. The helper also flags decoded output time below one second or a discrepancy from the stream header exceeding the larger of 0.5 seconds and 5% of declared audio duration; this is a completeness screen, not a measured sample-duration or platform rule. Do not normalize, limit, alter gain, trim, re-encode or replace source audio; do not infer pronunciation, absence of music, rights, or platform compliance from these metrics. If needed, inspect audio separately. Exit 0 = completed with no declared threshold flag; 1 = review; 2 = invalid/unavailable/incomplete measurement. One explicit regular MP4 is opened read-only through POSIX no-follow descriptors; existing local FFmpeg/FFprobe only, forced MP4 demuxer, external references and nonlocal protocols disabled, bounded file size, duration, audio sample-work estimate, process runtime and logs. JSON to stdout only; no network, installation, uploads, scheduling or publishing.
