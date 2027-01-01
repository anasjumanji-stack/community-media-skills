---
name: image-improvement-comparison
description: Compare explicitly selected local before/after still images for actual dimensions, alignment, edge and noise proxies, and changes after downsampling; support manual enhancement review without claiming improved quality.
---

# Image improvement comparison

Use for reviewing two authorized original or licensed still-image files when a resize, enhancement, or proposed upscaling may alter detail. Do not invoke an enhancer or fetch a model. The result measures changes, not quality, originality, copyright, or meaningful animation.

1. Work within the user-authorized project directory. Get the exact before and after paths; never scan folders or use network URLs, globs, hidden files or credentials. The helper only opens two explicit relative image paths within an explicitly supplied local root anchored to the current working directory. It requires safe POSIX directory-relative no-follow opens and Pillow if already available; do not install dependencies to run it.
2. Run the read-only script. It reports actual dimensions and basic grayscale edge/noise proxies for both images. It compares the enhanced candidate at baseline dimensions only if orientation/aspect and size permit a no-crop, no-upsample comparison.

   ```bash
   python scripts/compare.py --root ./authorized-art --before source.png --after candidate.png
   ```

3. Interpret the report carefully. More pixels are not more real detail; increased gradients can be sharpening, halos or added noise. Flat-area residuals can come from texture or compression, not just noise. A downsampled difference shows how the candidate differs from the baseline but cannot verify new high-resolution detail. Aspect mismatch, smaller candidate, ambiguous orientation, alpha changes, differing embedded ICC profiles or unavailable metrics require manual inspection; never stretch, crop or silently register images.
4. Inspect authorized before/after images at fit-to-screen and 100% crops, especially fine edges, text, faces, hands and textures. Reject invented or distorted details, clipped regions, halos, color shifts and changes to sacred text. Keep both originals; no automatic deletion, replacement, saving, execution of an external enhancer, upload or publication.

The script prints JSON only. Limits: 64 MiB per file, 16 million pixels per still, bounded 512-pixel analysis thumbnails, single-image formats only. It does not write image files, access any network service, or install anything.
