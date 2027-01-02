---
name: local-convex-safe-area-review
description: Review explicit convex polygon overlays against a supplied convex delivery safe area, measuring area breaches, canvas crop and same-shot polygon overlap. Use for rotated captions, slanted graphics and nonrectangular layout geometry, not measured pixels or claims of readability.
---

# Convex safe-area geometry review

Use an actual renderer/editor layout export or explicitly supplied polygon coordinates. Supply the final canvas in pixels and one reviewed convex safe polygon per delivery layout; never invent device or platform margins. This is a geometry-only review, not an image audit.

Provide ordered, strictly convex polygons (3–16 vertices, clockwise or anticlockwise), with x rightwards and y downwards. The safe polygons must be wholly inside the canvas. Overlay polygons may extend beyond the canvas so crop can be diagnosed. Concave, self-intersecting, repeated-vertex and degenerate shapes are rejected; do not silently replace them with bounding boxes or hulls. Each shot references a known safe-region ID. Each overlay ID is unique within that shot.

```json
{"schema_version":1,"canvas":{"width_px":1080,"height_px":1920},"safe_regions":{"delivery":{"polygon":[[60,140],[1020,140],[960,1680],[60,1680]]}},"shots":[{"id":"opening","safe_region_id":"delivery","overlays":[{"id":"angled-caption","polygon":[[110,210],[630,160],[650,250],[130,300]]}]}]}
```

```sh
python scripts/review.py < layout.json
```

Check each overlay's clipped area, safe-region breach, and canvas crop independently. Overlap is positive intersection area between two supplied polygons in the same shot; boundary contact alone is not overlap. Intentional layering needs human review. Numerical roundoff is tolerated only within a small fixed area tolerance; the output includes actual estimated square-pixel areas. Exit 0: supplied geometry passes. Exit 1: review crop, safe breach or overlap. Exit 2: invalid/incomplete schema.

Final render QA remains necessary: verify actual Arabic/script shaping, contrast, timing, QR decode, and the device UI. No network, installation, file writes, rendering, publication or claim of platform approval. Standard-library Python; bounded stdin only.
