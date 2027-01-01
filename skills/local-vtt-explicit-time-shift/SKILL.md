---
name: local-vtt-explicit-time-shift
description: Shift every cue in an explicitly authorized local plain WebVTT track by a user-supplied signed integer millisecond offset, preserving cue IDs and text, with exact inverse roundtrip. Offline strict subset with no inferred sync repair or overwrite.
---

# Shift a WebVTT track by an explicit offset

Use only when a signed integer millisecond offset has been explicitly chosen for the particular WebVTT track. Do not guess the appropriate offset or automatically adjust individual cues. This is a WebVTT-to-WebVTT timing change, not an SRT shift, format converter, translation, subtitle generator or alignment system.

Read one approved relative .vtt beneath the working project using safe no-follow access. Put stdout into a new authorized path with no-clobber redirection:

```sh
(set -C; python scripts/shift.py captions/source.vtt --shift-ms -250 --duration-ms 520000 > captions/new-shifted.vtt)
```

The optional media duration is a verified integer millisecond bound. Never overwrite or redirect into the source; shell redirection may create an empty destination on failure.

Strict supported plain WebVTT subset: exact WEBVTT header and blank separator, UTF-8 with optional leading BOM, LF/CRLF normalized to LF, exact MM:SS.mmm or two-digit HH:MM:SS.mmm and spaced arrow, positive intervals, nondecreasing start times, overlapping cues permitted. All cues must be either unnumbered or have unique numeric IDs. Preserve identifier presence and literal numeric strings, and all plain payload line text; output canonical two-digit-hour timestamps. Reject unsupported settings, metadata, NOTE/STYLE/REGION, mixed/arbitrary IDs, literal angle brackets/markup, reserved arrow payload, malformed syntax/control characters and ambiguous whitespace-only lines rather than stripping content.

Shift both endpoints by the same integer offset; refuse the entire track on negative time, two-digit-hour overflow (359,999,999 ms), or time outside the optional explicit duration. No cue clipping, renumbering, wrapping, interpolation, text changes, sorting or partial results. Reparse the output and reverse the shift; require exact ordered original identifiers, timestamp values and text lines.

This verifies the requested arithmetic and strict subset only, not audio synchronization, suitability of the shift, rendering, text accuracy or viewer quality. Inspect actual playback separately before any release.

Input ≤2 MiB, ≤5,000 cues, ≤200 lines/10,000 characters per cue, absolute offset ≤359,999,999 ms; stdlib only. Stdout output, no files written, network, media access, editing or publication. Exit 0 verified shift, 2 unsupported or out-of-range input and no output bytes.
