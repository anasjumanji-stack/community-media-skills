---
name: caption-word-time-range-review
description: Review explicit word-index and cue-index timing metadata for expected count coverage, ordering, containment, gaps and overlapping ranges. Offline speech/caption alignment planning only; no transcription or accuracy claims.
---

# Review word-to-cue timing metadata

Use with speech synthesis or alignment output when word-level timing needs checking against caption cue intervals. Provide explicitly authorized numeric metadata only, no spoken words, audio, text, account or filenames. Define the expected word count from the intended script independently of the alignment output; expected per-cue counts should come from the planned cue grouping. This helper cannot tokenize or confirm the script itself.

```sh
python scripts/review.py < approved_word_timings.json
```

```json
{
  "duration_ms":9000,"expected_word_count":3,
  "max_word_gap_ms":1200,"max_cue_gap_ms":2000,
  "cues":[
    {"index":1,"start_ms":0,"end_ms":2500,"expected_word_count":2},
    {"index":2,"start_ms":4000,"end_ms":8000,"expected_word_count":1}
  ],
  "words":[
    {"index":1,"cue_index":1,"start_ms":100,"end_ms":700},
    {"index":2,"cue_index":1,"start_ms":900,"end_ms":1500},
    {"index":3,"cue_index":2,"start_ms":4100,"end_ms":4700}
  ]
}
```

Cue indices are one-based contiguous in listed order. Expected per-cue word counts must sum to the explicit total; zero-word cues are permitted when part of the intended design. Word indices are one-based; missing/duplicate/out-of-range indices, inconsistent cue counts, unknown cue references, interval overlap, ordering reversal and timing outside the assigned cue are structural flags. Times are integer ms and half-open intervals inside the duration. Overlap is flagged even when a shorter nested interval ends before a longer earlier one. Touching boundaries are not overlaps. Gaps greater than the explicitly selected threshold are review flags, not errors: pauses can be valid. The tool compares internal gaps in sequence, not leading/trailing silence.

The results describe the supplied timing manifest only. Do not claim transcription, pronunciation, correct text, semantic timing, real subtitle synchronization, caption readability or audio quality from them. Verify actual audio and rendered playback separately; do not automatically stretch or shorten speech to clear a gap flag.

Strict bounded JSON stdin (1 MiB, up to 2,000 cues and 5,000 words), stdout JSON. No audio or video files read, no transcription/AI model, external calls, or writes. Exit 2 on malformed schema; 3 on structural or gap-review flags; 0 when no declared flags exist.
