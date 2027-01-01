---
name: blender-water-reflection-study
description: Compare an original flat dielectric water surface with two bounded roughness settings in a fresh Blender scene, using real scene objects and lights and an identical fixed camera. Use to prototype local reflection appearance without external textures, existing project modifications, or fluid simulation.
---

# Blender water reflection study

This helper sets up a small original flat pond with a Principled BSDF dielectric water-like surface, a stationary submerged base, surrounding banks, colored geometry, an emitting panel and area lights. Reflections come from physically motivated ray tracing of real objects/lights; no image-based fake reflection texture is used. Only the water surface roughness changes between the two optional comparisons. It is not a realistic fluid or optical measurement model and does not certify production quality.

Use a **fresh unloaded background Blender factory-startup session** only. Explicit synthetic-study authorization is required. The helper refuses loaded projects, non-factory contexts, an existing study scene/material or invalid bounded settings. It does not import, inspect, edit, save or relight existing artwork. No external assets, texture files, downloads or plugins are used.

## Run

```sh
blender --background --factory-startup --threads 2 --python-exit-code 2 \
  --python scripts/water_reflection.py -- --create-blank-study \
  --smooth 0.055 --rough 0.42 --ior 1.333 --transmission 0.65
```

Smooth roughness is 0.02–0.25, rough roughness 0.15–0.60 and at least 0.10 larger, dielectric index 1.30–1.38, transmission weight 0–0.85. These are stylized visual shader controls, not measured water parameters. Surface metallic is zero, the dielectric specular IOR-level is 0.5, and there are no fake reflection textures.

Nothing is written by default. Add `--render-demo --output-dir NEW_DIRECTORY` to produce `smooth.png` and `rough.png` as 160×160 CPU Cycles images with 16 samples and two fixed threads. The destination must not exist. The camera, objects, lighting, sample seed, resolution and all non-roughness shader inputs remain fixed. No Blender file is saved.

## Verify and inspect

- Confirm the surface is a flat mesh with dielectric Principled material, a controlled IOR and nonmetallic response. Geometry and camera remain unanimated.
- Confirm that the colored columns, panel and real area lights exist in the scene rather than a precomposited texture. Compare only roughness and inspect how actual reflected geometry changes.
- The structural test checks configuration bounds, isolation and that the roughness switch leaves other shader inputs and scene geometry/lighting unchanged; the optional actual-export test checks that the two small renders differ. Pixel difference alone does not measure physical accuracy or prove adequate artistry.
- Pure validation: `python -m unittest discover -s tests -p 'test_math.py'`. Blender structural test: `blender --background --factory-startup --threads 2 --python-exit-code 2 --python tests/test_blender.py`. Optional tiny real export smoke test: `blender --background --factory-startup --threads 2 --python-exit-code 2 --python tests/test_render.py`. The smoke test writes two temporary synthetic PNGs and removes only its own test directory.

No automatic application to an existing project, production claims, publication or network activity.
