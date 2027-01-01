---
name: srt-from-reviewed-cues
description: Generate an SRT subtitle track from explicitly reviewed user-authorized cue text and exact integer-millisecond intervals, preserving Unicode and line boundaries. Use before final subtitle-file inspection, without transcription, translation, media editing, or publishing.
---

# SRT from reviewed cues

Use after cue text and timings are reviewed for the intended local audio/video. Supply only original or authorized text. This helper generates a subtitle file, not a transcription or translation. It does not infer timing from speech or verify pronunciation, textual accuracy, reading speed, font rendering, or actual playback synchronization.

```json
{"duration_ms":4000,"cues":[{"start_ms":0,"end_ms":1600,"lines":["Hello, friend."]},{"start_ms":1800,"end_ms":3900,"lines":["Let's find the clue."]}]}
```

```sh
python scripts/build.py < approved_cues.json > new_authorized_track.srt
```

The shell creates or truncates the output, so use a new authorized path. Every cue must have a strictly positive interval within the declared duration, no overlaps, and one or two nonempty Unicode lines without embedded newlines, time arrows, markup brackets, or control/format characters. The helper preserves accepted text exactly (no normalization or translation); pre-review scripts that require special joiner/format characters before choosing this helper. Cue ordering and time format must be valid. SRT numbering and HH:MM:SS,mmm boundaries are generated deterministically as UTF-8; no file or media reads beyond stdin, no network, no publication.

Bounds: 2 MiB input; 3 hours; up to 2,000 cues and 160 characters per line. Exit 0 writes complete UTF-8 SRT; exit 2 reports invalid input on stderr and emits no partial track. Verify the generated track against the actual intended audio/video with a separate subtitle timing review and language review.
