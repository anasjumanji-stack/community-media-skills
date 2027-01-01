---
name: blender-leaf-shadow-sway-study
description: Build original articulated Blender foliage whose anchored leaves sway beneath a fixed directional light, casting changing patterned shadows on a stationary receiver. Use for a synthetic foliage-shadow motion study, not airflow simulation, existing scene edits, or image-quality assessment.
---

# Leaf shadow sway study

Create several original leaf meshes attached to different fixed branch anchor points. Individually keyed hinges sway according to a prescribed phase-offset wind curve, while the branch, light, camera and diffuse receiver plane remain fixed. The moving leaf silhouettes cast actual Cycles shadows onto a separate receiver region. Tests measure evaluated leaf-tip displacement and a simple shadow centroid/area proxy from the actual rendered receiver, not from a moving image overlay.

Tested on Blender 4.3.2. Specify 24–120 frames, 3–7 leaves, leaf span .28–.50 units, maximum sway 15–42 degrees, and one or two oscillation cycles. The parameters author motion; they do not estimate wind speed, shadow transport in real footage, plant dynamics, material deformation, or artistic quality.

Use a fresh background factory-startup session with explicit authorization for a new synthetic scene. Never open an existing project. Nothing is saved or rendered by default.

```bash
blender --background --factory-startup --threads 2 --python-exit-code 2 --python scripts/build_shadow.py -- --create-blank-test-scene --frames 49 --count 5 --leaf-span .42 --max-angle 35 --oscillations 1
```

Append --render-demo --output-dir NEW_DIRECTORY for three 96×96 fixed-camera previews using Cycles CPU, two threads, eight samples; the report includes receiver-region shadow proxy measurements. Append --save-blend --output-dir NEW_DIRECTORY for the new animated project. The directory must not exist. Run actual leaf geometry and rendered-shadow tests:

```bash
blender --background --factory-startup --threads 2 --python-exit-code 2 --python scripts/test_shadow.py
```

The image proxy weights pixels darker than a bright reference percentile in a designated receiver-only region. It is valid for the included synthetic scene only, not proof of lighting quality or correct shadows in unrelated artwork.
