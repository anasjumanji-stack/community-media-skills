---
name: safe-area-layout-review
description: Validate supplied per-shot overlay bounding boxes against explicit delivery safe regions and identify geometric crop, safe-region breaches, and overlaps in a local layout manifest. Use for planned overlay layout review, not for OCR, measured video frames, or claims of legibility.
---

# Safe-area layout review

Use the helper when actual overlay coordinates are available from a renderer, editor, design export, or explicit user-supplied manifest. Do not infer platform safe margins, fabricate coordinates, or treat the layout manifest as a measurement of the delivered footage. Require the intended final canvas and delivery safe rectangle(s) as explicit inputs.

1. Express all axis-aligned rectangles with top-left origin, positive width and height, and a single declared coordinate unit. Use `px` for final-canvas pixels, or `normalized` for fractions of the full canvas width and height. Do not mix units. Supply an explicit safe-region ID for every shot. Include each text, caption, QR, sticker, and other overlay bounding box that should be reviewed; do not invent missing boxes.
2. Pass a bounded, local JSON document on stdin:

   ```json
   {
     "schema_version": 1,
     "canvas": {"width_px": 1080, "height_px": 1920},
     "units": "px",
     "safe_regions": {
       "delivery-a": {"x": 70, "y": 120, "width": 940, "height": 1560}
     },
     "shots": [
       {
         "id": "intro",
         "safe_region_id": "delivery-a",
         "overlays": [
           {"id": "title", "box": {"x": 90, "y": 150, "width": 900, "height": 180}},
           {"id": "caption", "box": {"x": 90, "y": 1450, "width": 900, "height": 180}}
         ]
       }
     ]
   }
   ```

   ```bash
   python scripts/review.py < layout.json
   ```

3. Check all results, not merely the overall status. **Canvas crop** means part of a supplied rectangle lies outside the full canvas; **safe-region breach** means it exceeds the explicitly supplied delivery area. These can coexist. An **overlap** is a positive-area rectangle intersection within the same shot; touching edges and overlays in different shots do not overlap. Overlap beyond the canvas is still reported with its separately calculated visible area.
4. Review intentional layering manually: an overlay background behind its label may be deliberate. The script flags geometric intersections rather than deciding whether the renderer should change a design. Compare the final exported video visually at device size, verify script direction and glyphs, and inspect actual platform UI obstruction. A pass is only a pass for the supplied rectangles and safe region—not proof of readable text, correct rendering, accessibility, QR decodability, or platform publication.

Exit 0 = manifest geometry passes; exit 1 = review crop, breach or overlap; exit 2 = invalid/incomplete input. The helper is read-only, standard-library Python; it reads stdin and writes JSON to stdout, never loads video, uses network, installs software, modifies media, or publishes. It bounds the input at 256 KiB, 120 shots, 24 overlays per shot, 600 total overlays, 32 safe regions, and canvas dimensions up to 16,384 pixels.
