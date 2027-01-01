---
name: subtitle-safe-word-highlight-plan
description: Validate explicit numeric word-highlight token spans against declared activation windows, checking exact one-active-token coverage, token order and containment. Offline plan review only; no language, recitation or audio verification.
---

# Review a word-highlight activation plan

Use before rendering a planned word highlight. Provide only independently declared activation windows and numeric token indices/times, no words, text, sacred passages, audio or file names. The intended highlight behavior is exactly one active token at each instant within each declared activation window; outside windows, no highlight is expected. Deliberate pauses should be separate windows, not gaps within a window unless the design changes.

```sh
python scripts/review.py < approved_highlight_plan.json
```

```json
{"duration_ms":7500,"windows":[
 {"index":1,"start_ms":1000,"end_ms":2000,"expected_token_count":2,
  "tokens":[{"index":1,"start_ms":1000,"end_ms":1400},
            {"index":2,"start_ms":1400,"end_ms":2000}]},
 {"index":2,"start_ms":4000,"end_ms":4500,"expected_token_count":1,
  "tokens":[{"index":1,"start_ms":4000,"end_ms":4500}]}
]}
```

All timestamps are integer milliseconds with half-open spans. Windows must be indexed one-based, ascending and nonoverlapping. Token indices are one-based within each window; expected token count must come from the intended highlight segmentation, not from the timing list. Missing, duplicate/extra indices, input or timing order reversals and tokens outside their window are flagged. The sweep examines each exact interval between token edges: any gap (zero active tokens) or collision (two or more active tokens) is flagged and quantified. Correctly adjacent token spans are allowed. Outside-window token spans are flagged, not silently clipped as an approved plan.

These are activation and ordering assertions only. Even a perfect numeric partition does not establish which word is being recited/spoken, pronunciation, segmentation, script correctness, sacred text, actual highlight readability or visual synchronization. Inspect the authorized audio and rendered frames separately; do not fabricate missing words or shorten a recording to satisfy this plan.

Strict stdin JSON max 1 MiB, 500 activation windows, 5,000 tokens total. JSON stdout only, no media, file reads or network, no automatic editing or publication. Exit 3 on review flags, 2 malformed input, 0 no numeric plan flags.
