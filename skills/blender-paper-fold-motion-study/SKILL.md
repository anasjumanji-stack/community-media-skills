---
name: blender-paper-fold-motion-study
description: Build a synthetic connected three-panel Blender paper sheet with a fixed central strip and a timed two-crease fold sequence. Use for an origami-like planar deformation prototype and seam checks, not for paper mechanics, cloth simulation, or editing existing models.
---

# Paper fold motion study

Create one original rectangular sheet consisting of three connected, shared-edge mesh panels. The central strip stays flat and fixed; the left wing rotates about its fixed crease, followed by the right wing about its own crease. Each panel retains its prescribed edge lengths at integer frames. This is a changing two-dimensional sheet fold sequence, not an animated door, disconnected panels, material simulation, or an origami engineering prediction.

Tested on Blender 4.3.2. Specify 24–120 frames, panel width .25–1.0 world units, sheet height .40–1.50 units, and left/right fold angles 15–90 degrees. The sequential folds are parameterized geometrically. They do not predict tearing, stiffness, contact, or exact subframe edge lengths.

Use a fresh background factory-startup session with explicit new synthetic scene authorization. Do not open an existing project. Nothing is saved or rendered unless requested.

```bash
blender --background --factory-startup --threads 2 --python-exit-code 2 --python scripts/build_fold.py -- --create-blank-test-scene --frames 49 --panel-width .55 --sheet-height .9 --left-angle 70 --right-angle 85
```

Append --render-demo --output-dir NEW_DIRECTORY for three 96×96 fixed-camera previews (Cycles CPU, two threads, eight samples). Append --save-blend --output-dir NEW_DIRECTORY to save the new .blend. Existing directories are refused. Run actual seam, topology, motion and rendered-frame tests:

```bash
blender --background --factory-startup --threads 2 --python-exit-code 2 --python scripts/test_fold.py
```

Inspect the evaluated shared creases and folded sheet. The tests do not measure paper friction, folding forces, material thickness, real-world feasibility, or final artistic quality.
