---
name: blender-seedling-wind-bend-study
description: Build an original Blender anchored seedling that bends under an explicit oscillating sway curve with constant-length centerline and attached moving leaves. Use for a physically illustrative wind-bend prototype; not for plant growth, grass fields, aerodynamic simulation, or editing existing projects.
---

# Seedling wind bend study

Create a mature small synthetic seedling with a fixed soil contact and fixed shallow root geometry. The stem bends around its root using a prescribed signed angle, a sinusoidal wind oscillation with a smooth start/end envelope. Its continuous circular-arc centerline retains the authored stem length, and two original leaf meshes are attached to points on that centerline. Leaf hinges inherit the local stem tangent; a small authored leaf flutter shows secondary movement.

This is an illustrative bending model tested on Blender 4.3.2, not biological growth, physical airflow, plant mechanics, actual wind strength, or a material-stress simulation. Mesh discretization and between-frame interpolation approximate the continuous arc; contact and length tests are at integer frames.

Choose 24–120 frames, stem length .65–1.60 units, maximum sway 12–42 degrees, one to three oscillation cycles, and leaf span .18–.50 units. The seedling's geometry is original and fixed in scale; it bends, not grows.

Use a fresh background factory-startup session and explicitly authorize a new synthetic scene. Never open an existing project. No files are written by default.

```bash
blender --background --factory-startup --threads 2 --python-exit-code 2 --python scripts/build_bend.py -- --create-blank-test-scene --frames 49 --length 1.1 --max-angle 35 --cycles 1 --leaf-span .36
```

Append --render-demo --output-dir NEW_DIRECTORY for three 96×96 fixed-camera previews (Cycles CPU, two threads, eight samples) including the neutral and strongest positive/negative sway poses. Append --save-blend --output-dir NEW_DIRECTORY to save the new animated project. The directory must not exist. Run actual geometry tests:

```bash
blender --background --factory-startup --threads 2 --python-exit-code 2 --python scripts/test_bend.py
```

Inspect actual evaluated base position, stem centerline length, leaf attachment and tangent, and fixed roots. No airflow, stress, plant health, wind-speed, or aesthetic quality claim is inferred.
