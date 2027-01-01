---
name: blender-seed-shell-opening-study
description: Build a synthetic Blender seed-like pair of closed original solid husks that open around fixed base contacts to expose an interior shape, with actual measured seam gap. Use for a geometric opening study, not plant growth, biology, or existing project editing.
---

# Seed shell opening study

Create a matched pair of original solid half-shell meshes, each closed by an interior seam surface. Both contact the same fixed base point. Prescribed opposite hinge rotations open a measured upper seam gap to reveal a small original interior shape. Geometry is validated against a flat ground plane before animation. This is an illustrative opening, not germination, plant growth, a biological mechanism, or a physical fracture simulation.

Tested on Blender 4.3.2. Choose 24–120 frames, shell height .50–1.10 world units, half-width ratio .15–.24 of height, depth ratio .10–.20 of height, and opening angle 15–45 degrees on each side. The tapered closed shells and bounded angles keep their modeled base contacts fixed at all integer frames.

Use a fresh background factory-startup session and explicitly authorize a new synthetic scene. Do not open an existing project. No output is written by default.

```bash
blender --background --factory-startup --threads 2 --python-exit-code 2 --python scripts/build_shell.py -- --create-blank-test-scene --frames 49 --height .84 --width-ratio .22 --depth-ratio .16 --angle 40
```

Append --render-demo --output-dir NEW_DIRECTORY for three 96×96 fixed-camera previews (Cycles CPU, two threads, eight samples). Append --save-blend --output-dir NEW_DIRECTORY for the original animated .blend. The directory must not exist. Tests:

```bash
blender --background --factory-startup --threads 2 --python-exit-code 2 --python scripts/test_shell.py
```

Inspect actual mesh base positions and the upper seam separation. This study does not model biology, shell material properties, forces, actual impacts, or artistic quality.
