---
name: color-contrast-overlay-review
description: Calculate contrast ratios for explicitly declared opaque sRGB foreground and background colors against user-supplied thresholds. Use for local overlay-palette preflight; not for assessing real video frames, transparency compositing, text size, or accessibility conformance.
---

# Color contrast overlay review

Calculate the relative luminance contrast ratio of declared, opaque sRGB foreground/background pairs. Do not infer colors from video content or use a result to claim compliance, legibility, or accessibility. Real footage may vary with lighting, compression, transparency, outlines, or gradients.

1. Obtain explicit foreground and background color declarations for each overlay and a numeric minimum ratio chosen by the user for that overlay. Do not silently choose a threshold.
2. Use `opaque` only for a known, fully opaque flat sRGB color. Record unknown colors or partially/fully transparent colors as `unknown` or `transparent`; hold them for review rather than guessing a composite color. If a gradient or changing footage is not represented by a known, constant opaque background, mark the background unknown.
3. Use this exact UTF-8 JSON schema. IDs are unique, opaque ASCII letters, digits, underscores or hyphens, 1–64 characters. RGB channels are integers 0–255. The minimum ratio is a finite number from 1 to 21 inclusive.

```json
{
  "version": 1,
  "overlays": [
    {
      "id": "title-a",
      "foreground": {"state": "opaque", "rgb": [255, 255, 255]},
      "background": {"state": "opaque", "rgb": [0, 0, 0]},
      "minimum_ratio": 7
    },
    {
      "id": "caption-b",
      "foreground": {"state": "opaque", "rgb": [255, 255, 255]},
      "background": {"state": "transparent"},
      "minimum_ratio": 4.5
    }
  ]
}
```

The ratios above are illustrative user-supplied thresholds, not recommendations. For `unknown` or `transparent`, the declaration must contain only `state`; never add an RGB estimate.

Run the Python 3.9+ standard-library helper, which reads bounded JSON from stdin only:

```bash
python scripts/review.py < manifest.json
```

The helper converts each 8-bit sRGB channel to linear intensity using the 0.04045 breakpoint, computes relative luminance as 0.2126 R + 0.7152 G + 0.0722 B, and returns (lighter luminance + 0.05)/(darker luminance + 0.05). Threshold evaluation uses the unrounded calculated ratio, not its displayed rounded value.

Exit 0: all declared pairs meet their specified minima. Exit 1: at least one pair is below threshold or held for unknown/transparent color. Exit 2: invalid, malformed, oversized, or unreadable input. Inspect the individual results, including any held reasons. Do not report a held result as passed or failed numerically.

The helper never opens files, networks, images, or media; it accepts at most 1 MiB and 1,000 overlays. It does not evaluate actual rendered footage, text size, stroke thickness, anti-aliasing, accessibility conformance, or visual quality. Verify those independently when the task requires them.
