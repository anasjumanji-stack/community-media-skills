---
name: local-ocr-text-evidence-review
description: Compare explicitly supplied OCR text evidence against approved ordered text fragments with strict Unicode normalization, digit equivalence and optional Arabic vowel-mark removal. Use for targeted subtitle or overlay text evidence checks, not OCR, visual approval, or full-transcript verification.
---

# Review supplied OCR evidence against approved fragments

Use a trusted, approved fragment list and explicitly supplied OCR text in one UTF-8 JSON object. This helper does not read an image, extract OCR, make a network request, infer the intended text, translate, or create captions.

```json
{"ocr_status":"available","observed_text":"انتظر ٣–٥ ثوانٍ\nلا تلمس الزر","required_fragments":["انتظر 3–5 ثوان","لا تلمس الزر"],"ignore_arabic_vowels":true}
```

Read stdin and emit only a JSON evidence receipt:

```sh
python scripts/review.py < approved-text-evidence.json
```

Set `ocr_status` to `unavailable` and `observed_text` to null if OCR was not obtained; this returns UNKNOWN, never a match. For available evidence, the helper performs NFC normalization, maps Arabic-Indic and Eastern Arabic-Indic digits to ASCII digits without reordering, and collapses whitespace. Optional Arabic vowel handling removes only U+064B–U+0652 (including shadda, which can be meaningful); disable it if those marks matter. No letter substitutions, case folding, punctuation removal, decimal/reversed range repair, hamza removal, fuzzy matching, or negation deletion. Required phrases are exact normalized substrings in declared order with Unicode word boundaries at word-like ends; each consumes a nonoverlapping occurrence. Report missing or out-of-order fragments by list index. Repeated normalized nonempty OCR lines are flagged for review, even if repetition may be intentional. Receipt omits text itself.

Exit 0 means only ORDERED_FRAGMENTS_MATCHED for supplied OCR evidence, not approval or certainty. Exit 1 UNKNOWN or REVIEW_REQUIRED; exit 2 INVALID_INPUT. The helper does not prove legibility, correct frame/time, completeness, OCR accuracy, correct language, or absence of extra text, including contradictory negations outside a matched phrase. Check the full text and actual final visuals independently before any release. Preserve essential negations, numbers, punctuation and their context in approved fragments; never guess unavailable OCR.

Limits: JSON ≤256 KiB, 1–100 required nonempty fragments of ≤2,000 normalized characters, text ≤100,000 characters. Reject duplicate keys, unsupported controls, and inconsistent unavailable evidence. Python standard library only.

```sh
python -B -m unittest discover -s scripts -p test_review.py -v
```
