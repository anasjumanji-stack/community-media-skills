---
name: local-connected-twig-leaf-obj
description: Generate original seeded stem, branch and leaf OBJ geometry with exact serialized-index checks for connected twig roots and leaf tips before using it in local animation.
---

# Generate connected foliage geometry

Use this small local mesh generator when disconnected leaf or twig assets create floating silhouettes. It makes a faceted stem, 3–12 twig tubes and planar leaf blades; each twig starts at an existing stem vertex and each leaf starts at the corresponding twig endpoint. The receipt validates the serialized OBJ, nondegenerate triangular faces, explicit attachment edges and one vertex-connected component. Shared vertices alone do not establish manifold topology, bending behavior, UVs, a rig, botanical accuracy, or final visual quality.

```sh
(set -C; python scripts/generate.py --branches 7 --seed 194 > original-twig.obj)
python -B -m unittest discover -s scripts -v
```

Use a new authorized local output path. OBJ bytes go to stdout; JSON receipt to stderr includes SHA-256, vertex/face counts, root/tip index pairs and connectivity. The script runs with Python standard library, no network, model, downloads, or external scene. Import as one mesh (avoid splitting by group), add original materials and inspect the visible stem and leaf attachments while animating. Use the official [Blender OBJ import documentation](https://docs.blender.org/manual/en/5.0/files/import_export/obj.html) for import options and [Python random documentation](https://docs.python.org/3/library/random.html) for seeded generation. This is stylized original artwork, not a substitute for an anatomical or botanical model. Exit 0 on verified mesh; 2 on invalid inputs or failed geometry validation. No upload or publication.
