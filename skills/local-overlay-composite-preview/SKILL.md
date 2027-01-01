---
name: local-overlay-composite-preview
description: Alpha-composite two explicitly authorized local PNG stills at a specified pixel position for overlay placement review. Offline transparent preview only; no cropping, file modification, downloads or publication.
---

# Preview overlay placement on a still

Use an explicitly authorized base PNG and transparent RGBA overlay PNG from the current project. The base may be RGB or RGBA. Preserve inputs; use a new authorized output destination. This helper is for a local preview, not editing a video or checking an entire rendered sequence.

Requires existing Pillow; if unavailable, stop rather than installing or downloading anything. It reads only the two exact relative paths supplied under the working directory, rejects traversal, hidden paths, symlinks, nonregular files and non-PNG data. Use original or otherwise licensed media that you have permission to inspect and composite.

```sh
python scripts/composite.py < approved_overlay.json > composite-preview.png
```

```json
{"base":"frames/base.png","overlay":"frames/title.png","x":48,"y":72}
```

Coordinates are integer pixels from the base's top-left, with x rightwards and y downwards. The entire overlay rectangle must fit in the base; no negative positions, crop, resizing or automatic repositioning. PNGs must be static and upright. The overlay must contain some nonzero alpha and some nonopaque alpha; fully transparent or opaque layers are rejected. Different explicit ICC/gamma/sRGB metadata is rejected rather than performing silent color conversion. The checker uses pixel-channel alpha compositing, not a scene-linear color pipeline; output strips ancillary metadata and is a placement preview only.

Limits: 8 KiB input JSON, each file at most 16 MiB and four million pixels, output RGBA PNG to stdout only. Stderr has concise success/failure status. If anything is invalid, no output PNG is generated. The script never writes to files, mutates original PNGs, downloads assets, opens other files, or publishes.

Inspect actual placement, safe area, contrast, glyphs, transparency and visual occlusion on the preview. A technically successful composite is not proof of intended layout, accessibility, rights, caption correctness or final video quality.
