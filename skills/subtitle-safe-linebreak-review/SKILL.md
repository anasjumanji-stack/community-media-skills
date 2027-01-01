---
name: subtitle-safe-linebreak-review
description: Review declared subtitle line break locations against measured word widths, interword gaps and a supplied safe pixel width. Offline numeric line layout study, no glyph rendering or linguistic verification.
---

# Review planned subtitle line widths

Use when a caption layout already has measured word widths and a proposed set of line breaks. Measurements should be obtained in the intended font, size, shaping direction, kerning and output resolution; isolated words may not sum exactly to actual shaped lines in some scripts. The supplied widths are a design estimate, not a substitute for measuring actual rendered line boxes.

Supply only explicit numeric widths, adjacent gap widths and break positions. Do not include caption content, words, punctuation strings, private text or font files. Define the safe pixel width and maximum line count appropriate to the project.

```sh
python scripts/review.py < approved_line_plan.json
```

```json
{"captions":[
 {"id":"caption-1","word_widths_px":[80,120,100,70],"gap_widths_px":[10,12,10],
  "break_after_word_indices":[2],"safe_width_px":240,"max_lines":2}
]}
```

Widths and gaps are finite nonnegative measured pixels (word widths positive); break positions are strictly increasing one-based word indices ending each line before the final word. The gap between broken lines is not included in either line width. For each line, sum assigned word widths plus internal adjacent gaps and compare to the explicit safe width. Equality is accepted; overflow is flagged. Exceeding max_lines is separately flagged. The calculation uses decimal arithmetic from JSON values. Do not insert, delete or reposition a break automatically; visual and linguistic review determine whether a different line break makes sense.

This checks supplied width arithmetic only, not text direction, grammar, grapheme joins, font shaping, actual safe rectangle, glyph sizes, readability, line spacing, accessibility or rendered-video quality. Verify actual line bounds and the line-break choice in the proper language before publishing.

Strict stdin JSON max 1 MiB, 200 captions, up to 100 widths per caption; bounded finite decimal widths 0–10,000 pixels; JSON stdout only. No files, font rendering, text access, network, edits or publication. Exit 3 indicates review flags, 2 invalid schema, 0 no numeric layout flags.
