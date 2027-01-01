---
name: subtitle-safe-zone-preview
description: Generate a transparent PNG safe-area and subtitle-block geometry guide matching an explicitly authorized local base PNG. Offline editor guide only, not platform-specific zone certification or final subtitle review.
---

# Visualize subtitle safe-area geometry

Use when checking planned overlay placement on an existing local still. Choose a user- or project-defined safe rectangle in actual pixel coordinates. Do not assume a fixed platform UI safe area; confirm current target requirements separately. This tool draws geometric guide borders, not text, and does not alter or composite onto the base image.

Requires existing Pillow. Use an explicitly authorized static, upright PNG under the current working project. No installation, network or font/art downloads. Input is strict JSON:

```sh
python scripts/guide.py < approved_geometry.json > safe-guide.png
```

```json
{
  "base":"frames/example.png",
  "safe":{"x":48,"y":120,"width":624,"height":1000},
  "blocks":[
    {"id":"title-1","x":60,"y":140,"width":600,"height":160},
    {"id":"caption-1","x":60,"y":1010,"width":600,"height":90}
  ],
  "stroke_px":3
}
```

Coordinates are integer pixels from the actual base image top-left. Rectangles are half-open [x,x+width), [y,y+height); all must be within the canvas. Safe rectangle border is green, blocks wholly within it blue, and blocks extending beyond it red. Block colors reflect geometry only; they do not indicate whether captions are correct or whether text visually fits. Block intersections are reported in stderr as a count; touching edges are not overlap. Rectangles can intentionally overlap when separate captions are not shown at the same time, so inspect the source plan.

The helper verifies a bounded PNG (16 MiB, four million pixels, static and upright) at one explicit relative nonhidden path with no traversal/symlinks. Outputs a separate transparent RGBA PNG exactly the base dimensions, plain original geometric outlines, no fonts, labels, external assets or base pixels. Input 16 KiB, at most 100 blocks. A concise geometry summary goes to stderr. Invalid/out-of-canvas coordinates yield no PNG; the script never silently clips or moves a block.

View the guide composited in an authorized local editor, then verify actual subtitle boxes, glyphs, contrast, motion, platform interface overlays, accessibility and final video playback independently. A guide is not publication approval or quality certification.
