---
name: blender-dewdrop-leaf-slide-study
description: Author a synthetic Blender curved leaf and shiny water bead that follows its descending centerline with a known local normal offset and tangent guide. Use for deliberate bead-on-leaf motion studies, not for liquid adhesion, fluid simulation, or existing project edits.
---

# Dewdrop leaf slide study

Create an original curved leaf surface and moving spherical bead. The bead follows the leaf's analytically defined descending central path, with its center offset from the path by one radius along the local normal. A separate non-rendering guide records the actual surface target and tangent direction. This is a prescribed contact proxy, not a physical fluid, adhesion, hydrodynamic, collision, or droplet deformation model.

Tested on Blender 4.3.2. Choose 24–120 frames, leaf length 1.3–3.0 units, width .30–1.0 units, downhill elevation .15–.60 units, and bead radius .06–.16 units. The bead travels from path parameter .15 to .85 with eased motion. The mesh approximates the mathematical centerline; check its actual evaluated centerline samples and the bead/normal offset, not physical contact elsewhere on the leaf.

Use a fresh background factory-startup session and explicitly authorize a new synthetic scene. Never open an existing project. No output is written by default.

```bash
blender --background --factory-startup --threads 2 --python-exit-code 2 --python scripts/build_slide.py -- --create-blank-test-scene --frames 49 --length 2.1 --width .72 --slope .45 --bead-radius .11
```

Append --render-demo --output-dir NEW_DIRECTORY for three 96×96 fixed-camera previews (Cycles CPU, two threads, eight samples). Append --save-blend --output-dir NEW_DIRECTORY for a new animated .blend. The directory must not exist. Run:

```bash
blender --background --factory-startup --threads 2 --python-exit-code 2 --python scripts/test_slide.py
```

Review evaluated tangent and normal alignment, bead center displacement and actual fixed-camera motion. The tests make no assertion about fluid behavior, physical collisions, or final visual quality.
