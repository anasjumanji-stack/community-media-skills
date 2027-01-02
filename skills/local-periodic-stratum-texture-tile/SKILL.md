---
name: local-periodic-stratum-texture-tile
description: Generate an original seeded native RGB PNG with periodic layered rock or soil bands, curved stratum variation and grain, with decoded-pixel and wrapped-boundary evidence.
---

# Produce an original periodic stratum texture

Create a new opaque square RGB texture at 64, 128, 256 or 512 pixels with declared integer seed 0–4294967295. A fixed independently authored warm rock/clay palette and four periodic value-noise lattices supply curved band offsets, broad modulation and fine mottling. Smooth integer interpolation wraps lattice cells on both axes. This stylized rock/soil material is not a real site, texture photograph or physical geological model. Use as an original base material for cliffs or background art; evaluate the actual rendered scale, lighting and motion separately.

```sh
(set -C; python scripts/generate.py --size 256 --seed 731 > original-strata.png)
python -B -m unittest discover -s scripts -v
```

Writes only complete PNG bytes to stdout, JSON receipt to stderr. Redirect into a new authorized output path. Receipt includes seed, size, raw RGB SHA-256, PNG SHA-256, exact decoded-pixel verification and cross-edge sample equality at full-period shifted coordinates. Reports actual decoded first-to-last neighbor differences compared with interior adjacency. Neighboring pixels are not intentionally duplicated: periodicity is sample-function evidence, not proof of invisibility of seams after renderer filtering, mipmaps or compression. Inspect the repeated texture in the intended composition. No normals, geometry, perspective, motion, image search, asset downloads or artistic approval. No publication. Existing separately installed [Pillow Image API](https://pillow.readthedocs.io/en/stable/reference/Image.html), [MIT-CMU license](https://pillow.readthedocs.io/en/stable/about.html); no external assets/code or installation. Exit 0 verified PNG; 2 invalid input or verification failure.
