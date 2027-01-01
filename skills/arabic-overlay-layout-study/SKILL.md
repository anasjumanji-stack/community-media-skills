---
name: arabic-overlay-layout-study
description: Render a local transparent Arabic right-to-left overlay layout preview from explicitly supplied original text and an authorized local font using Pillow with RAQM. Fit lines without clipping; never infer linguistic accuracy or download fonts.
---

# Study Arabic overlay layouts

Use for a typographic preview of original or otherwise authorized Arabic text. Preserve supplied characters and manual line breaks; never invent or reconstruct protected text or substitute a missing line. This tool does not verify sacred text, translation accuracy, glyph coverage, font licensing, or the actual video composite.

Requires already-installed Pillow with RAQM/HarfBuzz shaping support and an explicitly authorized TTF/OTF file located under the current project directory. If Pillow/RAQM is unavailable, stop; do not fall back to unshaped or manually reversed Arabic, install packages, download fonts, or choose other font files. Choose a font with verified rights and Arabic coverage independently.

Supply exact JSON via stdin, redirect the generated transparent RGBA PNG to an authorized new destination:

```sh
python scripts/preview.py < approved_layout.json > overlay-preview.png
```

```json
{
  "font":"assets/fonts/example.ttf",
  "lines":["مرحبا يا صديقي","هذه لوحة بسيطة"],
  "width":720,
  "height":400,
  "margin_px":32,
  "line_gap_px":12,
  "min_font_px":22,
  "max_font_px":70,
  "color":"#FFFFFFFF"
}
```

Use manually chosen nonempty single lines (up to eight, 480 total Unicode characters). The helper rejects formatting controls, bidi overrides and embedded line breaks, and requires Arabic-script letters per line. It uses RAQM with direction RTL and language ar, aligns each measured glyph bounding box to the right margin, and centers the measured line stack vertically. It chooses the largest integer font size within the approved range that fits; it does not wrap, reorder or shorten text. If there is no fit or no drawn content, it returns a failure without output PNG. Actual alpha pixels are checked against the requested safe area. Foreground color is explicit four-channel hex with nonzero alpha.

The preview canvas is bounded to 4 million pixels, font to 16 MiB, input to 16 KiB. Font path is a relative .ttf or .otf in the current authorized project, with no traversal, hidden segments or symlinks; only the specified regular file is read. PNG bytes go to stdout and a concise fit status to stderr. No network, font search, file writes or publishing by the script.

Inspect the actual PNG for connected letter shapes, diacritics, missing glyphs, baseline and legibility. Font bounding-box fit alone does not prove glyph correctness or readability. Review the final composite on the real video at mobile size and on representative shots before publishing.
