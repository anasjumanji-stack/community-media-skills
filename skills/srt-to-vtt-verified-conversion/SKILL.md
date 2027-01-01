---
name: srt-to-vtt-verified-conversion
description: Convert an explicitly authorized existing local SRT file to WebVTT while preserving cue IDs, timestamp milliseconds and cue text, with strict bounded validation and a structural round-trip check. No translation or subtitle creation.
---

# Convert an existing SRT to WebVTT

Use for an existing, explicitly approved local SRT (not generating captions from new cue metadata). The converter reads only the specified regular relative .srt under the authorized current project directory, with POSIX no-follow file access. It writes no files itself: WebVTT bytes go to stdout only, and a concise result to stderr.

Use an explicitly approved new output path. In a POSIX shell, enable no-clobber to prevent accidental overwrite:

```sh
(set -C; python scripts/convert.py captions/source.srt > captions/new-output.vtt)
```

The caller's redirection creates the destination (possibly empty on a failed conversion); the script does not overwrite the source, modify files or choose a destination. Do not redirect into the source or another existing file. Windows users should use an equivalent no-overwrite output method.

Accepted subset: strict UTF-8 (optional leading UTF-8 BOM), LF or CRLF (converted to canonical LF), numeric cue identifiers (unique integer IDs), exact HH:MM:SS,mmm timing with spaces around the single arrow, positive intervals, nondecreasing start timestamps; overlapping intervals are allowed. Cue text may have multiple lines and is preserved codepoint-for-codepoint apart from line-ending normalization. Blank lines delimit cues; ambiguous whitespace-only lines, unsupported timing settings, controls or malformed structure are rejected. Hours are two digits, minutes and seconds 00–59. A terminal newline is optional. Empty tracks are rejected.

The output uses WEBVTT header, the same cue identifier and time value with dot instead of comma as the millisecond separator, and the same line text. As a strict interoperable subset, payloads containing the reserved arrow delimiter or literal angle-bracket markup are rejected rather than silently transformed. Styled SRT, literal angle-bracket text, unsupported syntax or format extensions need an explicit specialized review. Entities and exact literal text are preserved, but different subtitle players may interpret markup/entities or whitespace differently. No text correction, translation, timing adjustment, reading-rate change or guesses.

The converter parses its own generated WebVTT with a separate parser and compares all ordered cue IDs, start/end milliseconds and text lines to the parsed original before emitting output. This verifies a structural semantic round trip, not subtitle appearance, accessibility, spelling, actual synchronized playback, translation accuracy or platform acceptance. Inspect the final file in the intended player separately.

Input size ≤2 MiB, ≤5,000 cues, ≤200 lines/cue, ≤10,000 characters/cue, strict text controls. No network, installs, file or account changes, publishing or external dependencies. Exit 0 on exact structural round trip; exit 2 on unsupported/malformed/unsafe input, with no WebVTT bytes emitted.
