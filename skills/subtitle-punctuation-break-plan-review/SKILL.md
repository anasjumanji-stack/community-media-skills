---
name: subtitle-punctuation-break-plan-review
description: Review selected subtitle line-break token anchors against manually supplied preferred punctuation-boundary labels. Offline editorial plan comparison, not linguistic or punctuation inference.
---

# Review line breaks against reviewed punctuation boundaries

Use when a language-aware editor has marked possible line-break boundaries for a caption and selected particular token anchors. Supply only opaque token IDs in source order and manual labels for each internal boundary. No token text, punctuation characters, actual script, timestamps or video are needed.

```sh
python scripts/review.py < approved_punctuation_breaks.json
```

```json
{"captions":[{"id":"caption-1","tokens":["t1","t2","t3","t4"],
 "boundaries":[
  {"after_token_id":"t1","preference":"avoid"},
  {"after_token_id":"t2","preference":"preferred"},
  {"after_token_id":"t3","preference":"allowed"}],
 "selected_break_after":["t2"]}]}
```

All IDs are opaque and unique within each caption. Each internal token anchor must have a reviewed declaration: preferred, allowed, avoid, or unknown. The final token is not an internal line break. Missing or unknown labels are review items rather than guesses. Selected anchors must be internal, unique and in source sequence order. Selecting an avoid or unknown boundary is flagged; unselected preferred boundaries are reported only as options, not defects, because layout or meaning may justify another break.

The checker never infers punctuation, syntactic units, natural pauses, language-specific typography, or content. Verify actual language, context and rendered line width with a qualified reviewer independently. Do not automatically move a break on numerical or declared preference alone.

Stdlib bounded stdin JSON max 1 MiB, 200 captions, 100 tokens each, 5,000 total tokens. JSON stdout only; no media, files, classification model, network, edits or publication. Exit 3 on review flags, 2 malformed input, 0 no declared plan flags.
