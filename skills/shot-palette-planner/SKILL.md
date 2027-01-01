---
name: shot-palette-planner
description: Generate a cohesive three-level shot lighting palette from explicit sRGB base, accent and sky colors using linear-light blending, with optional-caption contrast estimates. Offline planning only, not rendered-footage or aesthetic validation.
---

# Plan a shot palette

Use this when setting up lighting color references or paint swatches for an original animated shot. Choose the base, accent and sky colors with the user or existing visual brief. Do not use this helper to infer lighting from actual media, claim aesthetic quality, or copy a third party's artwork.

Run the stdlib-only helper:

```sh
python scripts/plan.py < approved_palette_input.json
```

```json
{
  "base":"#94745C",
  "accent":"#DC9D42",
  "sky":"#B7D1F0",
  "caption":"#FFFFFF",
  "sky_mix":0.18,
  "shadow_strength":0.45,
  "highlight_strength":0.25,
  "minimum_caption_contrast":4.5
}
```

Supply exact six-digit sRGB hex colors, and finite numbers in 0–1 for the three strengths. Set minimum_caption_contrast between 1 and 21 as a **chosen** contrast threshold, not a guarantee of readability. caption may be null when no comparison is requested.

The helper decodes sRGB to linear light before mixing. The ambient reference blends sky toward base; the base and accent midtone swatches each blend toward sky, using the same sky_mix factor. Shadow swatches scale their corresponding linear midtone toward black (shadow_strength), highlights blend it toward white (highlight_strength). Outputs are encoded back to sRGB hex; relative luminance and contrast estimates use the actual rounded output swatches. These are design references, not physically based material/lighting calculations: tone mapping, color management, light placement, occlusion, atmosphere, reflections and texture still need a real render.

Caption comparison uses relative luminance contrast against **uniform** output swatches. It does not test antialiasing, actual glyphs, gradients, outlines, motion, translucency, color adaptation, or the rendered frame. Review caption readability in representative full-resolution frames; adjust the caption's backing or location if the real rendered scene fails. A palette with low contrast can still be appropriate away from text, and no palette guarantees visual quality.

No models, rendering, files, uploads, or external calls. Exact bounded stdin JSON (16 KiB), stdout JSON.
