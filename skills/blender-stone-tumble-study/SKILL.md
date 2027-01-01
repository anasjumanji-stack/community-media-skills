---
name: blender-stone-tumble-study
description: Build an original faceted Blender stone that turns over successive ground-contact polygon edges, with explicit contact pivots and evaluated vertex checks. Use to prototype angular tumbling rather than rolling a sphere; not for rigid-body simulation or real rock movement.
---

# Stone tumble study

Create a faceted, convex, extruded six-sided synthetic stone on a flat ground plane. Each turn uses a different leading polygon vertex as a fixed world-space pivot until the next edge reaches the floor. The rotation is around the lateral axis, and the stone's translation is solved from that pivot, not from an assumed sphere radius. This is a prescribed kinematic pose study, not a rigid-body solver, geological model, or guarantee of subframe contact.

Tested on Blender 4.3.2. Choose 1–6 turns, 8–32 frames per turn, overall cross-section scale .30–1.20, and extrusion width .20–1.00. The original stone is unbranded synthetic geometry, designed solely for this demonstration. The script checks analytic ground clearance before creating objects.

Use a fresh background factory-startup session with explicit blank synthetic scene authorization. Never open an existing Blender file. No files are written by default.

```bash
blender --background --factory-startup --threads 2 --python-exit-code 2 --python scripts/build_tumble.py -- --create-blank-test-scene --turns 3 --frames-per-turn 12 --scale .65 --width .60
```

Append --render-demo --output-dir NEW_DIRECTORY to render three 96×96 fixed-camera poses with Cycles CPU, two threads and eight samples. Append --save-blend --output-dir NEW_DIRECTORY to save the new animated project. The directory must not exist. Run actual evaluated geometry tests:

```bash
blender --background --factory-startup --threads 2 --python-exit-code 2 --python scripts/test_tumble.py
```

Review the integer-frame pivot positions and floor-contact extrema. No collision, friction, momentum, geological behavior, or artistic quality is inferred from successful tests.
