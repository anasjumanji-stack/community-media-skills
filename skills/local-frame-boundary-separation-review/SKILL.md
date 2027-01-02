---
name: local-frame-boundary-separation-review
description: Measure actual native RGB subject/background pixel-pair luminance separation near human-marked silhouette boundaries on a local PNG.
---
# Measure local boundary contrast in an actual frame

Choose an authorized native-resolution frame PNG. Independently annotate subject-side and nearby background-side pixel coordinates in the same frame, distributed along a visually verified silhouette. Supply 5–200 distinct ordered pairs, maximum distance 1–64 pixels, and desired minimum luminance ratio 1–21. Null pairs indicate missing evidence and yield UNKNOWN without an aggregate. Do not guess coordinates or infer a subject from a flat pixel color.

The script decodes actual RGB pixels. Treat the supplied PNG as sRGB for this narrow diagnostic, convert channels to linear values, and compute relative-luminance contrast ratio separately for each pair. Report the minimum, median, count below the declared threshold, and individual ratios. This measurement does not establish automatic readability, opacity, correct segmentation, meaningful motion, accessibility compliance, artistic quality or publication approval. Review actual playback and resolution independently. A low ratio is a reason to examine that location, not an automatic artistic failure.

Manifest keys: image (authorized regular PNG basename), pairs (each [[subject_x,subject_y],[background_x,background_y]] or null), max_distance_px, min_ratio. Native 8-bit RGB PNG only, width and height at most 2048, file at most 8 MiB. No animation, transparency or color profile/transfer metadata. Local Pillow is required; no installer, vendor code, network, edits, uploads or publication.

```sh
python scripts/review.py --root ./approved-frames < boundary.json
python -B -m unittest discover -s scripts -v
```

Exit 0 for computed ratios including low flags, 1 UNKNOWN, 2 invalid input. Coordinates are native top-left indexes. References for the independent luminance calculation: https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum and https://www.w3.org/WAI/WCAG21/Understanding/three-flashes-or-below-threshold. Applying the arithmetic here is not a WCAG assessment.
