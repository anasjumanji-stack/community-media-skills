---
name: subtitle-timing-audit
description: Audit local UTF-8 SubRip subtitle files for timestamp syntax, sequence, overlap, duration, readability indicators and exact cue alignment across tracks before video delivery.
---

# Subtitle Timing Audit

Use this offline, read-only tool with media subtitles you are authorized to inspect.
It needs Python 3.9+ and no packages, accounts, network, or services.

```sh
python scripts/audit.py captions.srt --compare translated.srt --media-duration 525
```

Supply media duration in seconds if measured from the final video.
Optional comparisons are for tracks intentionally sharing segmentation and timing.
Use `--help` for adjustable duration, characters-per-second and line-length
thresholds. A JSON report contains counts and cue positions, not text or paths.
Exit 0 denotes structurally valid tracks with exact alignment; readability
warnings still require review. Exit 1 denotes structural/alignment errors;
exit 2 denotes invalid input or unsupported file format.

## Review gates

- Check malformed timestamps, invalid durations, sequence, overlaps and
  media bounds. Gaps can be intentional and are not automatically errors.
- Review flagged short/long cues, long lines and estimated reading speed.
  Thresholds are screening defaults, not universal standards. Character counts
  use Unicode code points without whitespace or basic markup; languages,
  graphemes, font widths and accessibility requirements differ.
- Compare exact start/end milliseconds and cue count for each requested track.
  Valid differently segmented translations should be judged separately.
- Review actual subtitles on the final video, check audio synchrony by listening,
  spelling, language meaning and accessibility manually. This tool does not
  translate, transcribe, judge translation quality or establish speech alignment.
- Do not use a passing report as publication permission.

The parser accepts UTF-8 (including BOM), strictly timed numbered SRT blocks,
and rejects unsupported timestamp syntax, oversized files, symlinks and
nonregular files. It never modifies source text or output files.
