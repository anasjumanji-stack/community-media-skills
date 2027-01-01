---
name: caption-timecode-roundtrip-review
description: Verify explicit millisecond values against canonical SRT timecodes, detecting representation mismatch, invalid fields and two-digit-hour overflow. Offline numeric conversion check, not cue timing or subtitle content validation.
---

# Review SRT timecode conversion

Use when exchanging caption timing between a numeric millisecond system and a canonical SRT-style timecode. Supply paired intended integer milliseconds and exact timecode strings, with opaque IDs only. The checker does not read SRT files, extract cues, inspect text, or evaluate audio synchronization.

```sh
python scripts/review.py < approved_timecodes.json
```

```json
{"entries":[{"id":"first-start","milliseconds":0,"timecode":"00:00:00,000"},
            {"id":"first-end","milliseconds":12345,"timecode":"00:00:12,345"}]}
```

The supported canonical format is exactly HH:MM:SS,mmm with two-digit hours 00–99, minutes/seconds 00–59 and three-digit milliseconds. The supported range is 0 to 359,999,999 ms (99:59:59,999). Do not silently wrap hours, accept noncanonical delimiters, or round fractional timestamps. Values outside this range are flagged as overflow/underflow; malformed timecode strings and mismatches are reported individually. The report contains canonical encoded timecode and decoded milliseconds where available, plus a strict equality/round-trip result.

This is a narrow representation test only: correct conversion does not establish that a caption interval is valid, in order, synchronized, permitted, or readable. Review actual cue structure and playback separately. Other formats may support wider hour fields or different separators; this checker deliberately does not.

Strict schema and bounds: stdin JSON max 1 MiB, up to 5,000 entries; milliseconds integer between -10^12 and +10^12 (out-of-format values flagged), timecode printable ASCII string 1–32 characters. JSON stdout only, no filesystem, network, media or external changes. Exit 3 on conversion flag, 2 invalid schema, 0 exact paired values.
