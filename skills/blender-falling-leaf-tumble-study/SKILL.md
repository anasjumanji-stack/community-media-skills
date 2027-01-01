---
name: blender-falling-leaf-tumble-study
description: Build an original rigid synthetic Blender falling leaf with prescribed lateral drift, multi-axis tumbling, and support-point floor clearance at integer frames. Use for falling-leaf motion prototypes, not aerodynamic simulation, ground-pivot rolling, or existing project edits.
---

# Falling leaf tumble study

Create one original curved polygonal leaf that falls and drifts laterally, rotates around its own axes while airborne, and ends in a grounded resting pose. The leaf shape remains rigid. The lowest transformed vertex determines the vertical translation needed to maintain the prescribed clearance from a flat plane. This differs from a stone pivot tumble (no ground pivots during fall) and a drifting particle field (one coherent leaf).

Tested on Blender 4.3.2. Choose 24–120 frames, start clearance .6–2.2 units, leaf length .20–.55 units, horizontal drift .20–.85 units, and one or two authored full roll turns. The pitch and yaw are bounded authored secondary movements. Ground contact is evaluated at integer frames; interpolated subframes are not asserted to satisfy exact floor clearance or a physically valid trajectory.

Use a fresh background factory-startup session with explicit authorization for a new synthetic scene. Never open an existing project. No output is written by default.

```bash
blender --background --factory-startup --threads 2 --python-exit-code 2 --python scripts/build_fall.py -- --create-blank-test-scene --frames 49 --start-clearance 1.4 --leaf-length .44 --drift .65 --turns 1
```

Append --render-demo --output-dir NEW_DIRECTORY for three 96×96 fixed-camera previews (Cycles CPU, two threads, eight samples). Append --save-blend --output-dir NEW_DIRECTORY to save the new animated .blend. The directory must not exist. Run actual evaluated contact and rotation tests:

```bash
blender --background --factory-startup --threads 2 --python-exit-code 2 --python scripts/test_fall.py
```

Inspect actual lowest-vertex clearance, rigid distances, drift and evaluated orientation. This authored geometric study does not model airflow, drag, lift, leaf flexibility, collisions away from the flat floor, or aesthetic quality.
