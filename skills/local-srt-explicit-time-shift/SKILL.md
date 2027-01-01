---
name: local-srt-explicit-time-shift
description: Apply an explicitly requested signed integer-millisecond offset to every cue in an authorized local SRT, preserving IDs and text. Strict local validation and no-clobber stdout-only output; no inferred timing repair or alignment.
---

# Shift an existing SRT by an explicit offset

Use only after the user explicitly chooses a signed millisecond shift for the relevant subtitle track (for example, -250 moves all cues 250 ms earlier). Do not choose or infer a shift from video, audio, cue gaps or perceived synchronization. This tool is not a format converter, subtitle generator, translation tool or automatic repair.

Input must be an authorized relative .srt file under the current project directory. The program reads only this file through safe POSIX no-follow file descriptors. Output is SRT bytes to stdout; it never writes, edits or replaces the source itself. In a POSIX shell use no-clobber on a **new** authorized output:

```sh
(set -C; python scripts/shift.py captions/source.srt --shift-ms -250 --duration-ms 520000 > captions/shifted.srt)
```

The optional duration is the verified allowed media duration in integer milliseconds, not guessed from captions. Redirection can create an empty file when conversion fails; never redirect to an existing/source path. Use equivalent safe no-overwrite output behavior on other shells.

Accepted strict subset: UTF-8 optional leading BOM, LF or CRLF normalized to LF, numeric cue IDs unique as numbers, exact canonical HH:MM:SS,mmm timing with a single spaced arrow, positive intervals, nondecreasing starts, overlapping cues permitted. Preserve cue ID string and each cue text line exactly (except newline representation); style markup remains raw unchanged and is not interpreted. Whitespace-only lines, unsupported timing extensions, malformed controls or structure are rejected. Empty tracks are rejected.

Apply the same integer offset to both endpoints of every cue; no partial output, clipping, wrapping, interpolation, per-cue shifts, trimming, automatic sorting or adjustment. Fail if any shifted endpoint is negative or exceeds canonical two-digit-hour maximum 99:59:59,999 (=359,999,999 ms), or optional duration. Preserve all original cue durations and relative differences. Verify generated SRT by parsing it again and undoing the requested offset on every timestamp; compare ordered IDs, original timestamps and text lines before emitting bytes.

This verifies exact requested arithmetic, not whether a shift is appropriate or actual synchronization improved. Review playback and final captions independently. Input ≤2 MiB, 5,000 cues, 200 lines and 10,000 characters per cue; signed offset magnitude at most 359,999,999 ms. No network, installation, media files, editing or publishing. Exit 0 verified shift; exit 2 invalid/unsupported/unsafe input or any out-of-range cue, with no SRT bytes emitted.
