---
name: local-srt-reviewed-payload-integrity
description: Compare approved and revised SRT cue IDs, order and exact full text while independently reporting timestamp edits after retiming.
---
# Review exact SRT payload integrity

Supply two authorized UTF-8 SRT strings in a JSON object on stdin, keys approved_srt and revised_srt. Set revised_srt to null if unavailable; this returns UNKNOWN after validating the approved track. Accept numeric cue identifiers, canonical HH:MM:SS,mmm timestamp intervals with a single spaced arrow, positive durations and nondecreasing starts. Normalize CRLF line ends and a leading UTF-8 BOM only.

All payload code points, punctuation, digits, negation, internal line breaks, whitespace and markup are preserved exactly. Do not use normalization, fuzzy matching or case folding. Compare cue IDs as literal digit strings and their relative order. Report missing or added cue IDs, reordered shared identifiers, and whole payload differences using cue ordinals, never subtitle content. Timing differences are separate; a matching payload is not a timing approval. Reflow counts as text change. The parser accepts canonical single blank-line separators, 1–9 digits per unique numeric cue ID, at most 200 payload lines, and 5,000 cues per track. Input size at most 2 MiB.

```sh
python scripts/review.py < approved-and-revised.json
python -B -m unittest discover -s scripts -v
```

Exit 0 payload matched even with timing edits; 1 text differing or revised track unavailable; 2 invalid input. Inspect actual playback, typography, narration synchronization, translation, rights and domain review independently. Never upload subtitles, reveal their contents or claim visual/medical approval. Standard library only; no network calls or file writes.
