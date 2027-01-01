---
name: local-vtt-to-srt-verified-conversion
description: Convert an explicitly authorized existing local plain WebVTT file to SRT, preserving cue text and exact timestamp milliseconds and verifying an ordered round trip. Offline strict subset, no translation or automatic repair.
---

# Convert WebVTT to SRT

Use when an existing local WebVTT subtitle track needs conversion to SRT, not when creating, translating, retiming or transcribing captions. Read only an explicitly authorized relative .vtt under the current project directory. The converter uses POSIX no-follow access and emits bytes to stdout; it does not write, modify or replace the source.

Use a new explicitly authorized output path with no-clobber redirection in a POSIX shell:

```sh
(set -C; python scripts/convert.py captions/source.vtt > captions/new-output.srt)
```

A shell can create an empty output if conversion fails; never redirect into the source or an existing file. Use equivalent no-overwrite behavior on other platforms.

Supported WebVTT subset: exact plain WEBVTT header and blank separator, UTF-8 optional leading BOM, LF or CRLF normalized to LF, canonical timestamps HH:MM:SS.mmm (00–99 hours) or MM:SS.mmm, one spaced arrow, positive intervals and nondecreasing starts; overlapping cues allowed. Cues can all have unique numeric ID lines or all omit IDs. Preserve numeric IDs exactly when present; assign sequential one-based SRT IDs only when every WebVTT cue is unnumbered. Mixed IDs or arbitrary nonnumeric cue identifiers are rejected rather than silently lost. Cue text lines are preserved exactly except newline representation.

Reject unsupported WebVTT header/metadata, NOTE/STYLE/REGION blocks, cue settings after timing, literal angle-bracket/markup or reserved arrow in payload, embedded BOM/control characters, whitespace-only lines, malformed or empty cues, and timestamps outside SRT's 99:59:59,999 range. Styled/cross-format extensions and markup need separate explicit handling; do not silently strip or rewrite them. Raw entities are preserved, but player-dependent display interpretation cannot be verified by syntax conversion.

Convert the same exact timestamp values to HH:MM:SS,mmm, then independently parse the generated SRT and compare ordered output IDs, timestamps and text against the planned mapping. A successful roundtrip is structural only, not proof of correct spelling, translation, subtitle synchronization, actual rendering or platform acceptance. Review the resulting track in the intended player separately.

Input ≤2 MiB, ≤5,000 cues, ≤200 lines/cue, ≤10,000 characters/cue; no dependencies beyond Python stdlib, network, file writes or publication. Exit 0 verified conversion; exit 2 invalid/unsupported/unsafe input, with no SRT bytes emitted.
