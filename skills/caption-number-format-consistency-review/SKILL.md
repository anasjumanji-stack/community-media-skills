---
name: caption-number-format-consistency-review
description: Compare explicitly paired caption numeric tokens after strict normalization of integer/decimal digits, including Arabic-Indic and Eastern Arabic-Indic digits. Offline numeric equality review, not linguistic, unit or translation verification.
---

# Review numeric token consistency

Use after a qualified reviewer has paired source and translated caption IDs and identified the numeric tokens to compare in the same semantic order. Supply only opaque cue IDs and numeric strings, not sentences, text, names, or private data. Number positions must represent matching concepts; the tool cannot infer reordering, missing context, units, currencies, percent signs, dates, time formats, ratios or ranges.

```sh
python scripts/review.py < approved_numeric_pairs.json
```

```json
{"pairs":[{"id":"cue-1",
 "source":[{"token":"1,234.50","decimal_mark":".","group_mark":","}],
 "candidate":[{"token":"١٬٢٣٤٫٥٠","decimal_mark":"٫","group_mark":"٬"}]}]}
```

Each token declares exact decimal mark (period, comma, Arabic decimal separator, or null) and grouping mark (period, comma, Arabic thousands separator, ordinary space, narrow no-break space, or null). Marks cannot be the same. Supported digits are ASCII, Arabic-Indic U+0660–0669 and Eastern Arabic-Indic U+06F0–06F9. Optional initial ASCII plus/minus or Unicode minus is allowed. Grouping must be three-digit groups, decimal fractions plain digits, no exponents or other symbols. Ambiguous or invalid formatting is a review flag rather than guessed numeric value. Leading/trailing zeros normalize without floating-point arithmetic; equivalent decimal values are compared exactly, including negative zero.

Pair tokens in the explicitly reviewed order. Missing/extra numeric positions, invalid formatting and unequal normalized values are flags. The output checks numeric value consistency only; even equal numbers do not establish correct translation, units, locale formatting conventions, context, religious accuracy or textual correctness. Review the actual caption and its meaning separately.

Strict stdin JSON max 1 MiB, 1,000 paired cues, 20 tokens per side/cue, 5,000 total numeric tokens, token strings 64 codepoints max. Stdout JSON only; no files, actual subtitles, translation models, network, edits or publication. Exit 3 on review flags, 2 malformed schema, 0 no declared numeric discrepancies.
