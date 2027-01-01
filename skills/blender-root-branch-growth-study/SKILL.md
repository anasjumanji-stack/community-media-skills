---
name: blender-root-branch-growth-study
description: Build an original connected Blender root branching network with staged inward-to-outward length growth using animated shared-vertex centerlines and a skinned renderable mesh. Use for a synthetic branching geometry study, not botanical simulation, stem growth, or modifying existing artwork.
---

# Root branch growth study

Create an original branching root-like tree of shared-vertex centerline edges. The main root extends downward first; lateral branches and secondary tips lengthen from their parent junctions in staggered order. Integer-frame shape keys deform a single connected graph, and a Blender Skin modifier gives it a renderable tubular form. The starting compact graph has small nonzero lengths so no edges collapse. This is a geometric visualization, not a botanical model, soil-interaction simulation, or prediction of root development.

Tested on Blender 4.3.2. Choose 24–120 frames, overall root extent scale .65–1.35, and centerline root radius .025–.070 units. The original branching arrangement and relative growth schedule are fixed; the root base is stationary. A shared vertex represents each connection. Tests examine the actual evaluated centerline topology and junction positions with the Skin modifier temporarily disabled, and verify the enabled renderable graph and actual previews; no assertion of watertight manufacturing geometry is made.

Use a fresh background factory-startup session with explicit authorization for a new synthetic scene. Never open an existing project. No files are written by default.

```bash
blender --background --factory-startup --threads 2 --python-exit-code 2 --python scripts/build_roots.py -- --create-blank-test-scene --frames 49 --scale 1 --radius .045
```

Append --render-demo --output-dir NEW_DIRECTORY for three 96×96 fixed-camera previews (Cycles CPU, two threads, eight samples), or --save-blend --output-dir NEW_DIRECTORY to save the new animated .blend. The directory must not exist. Run actual graph/junction and preview tests:

```bash
blender --background --factory-startup --threads 2 --python-exit-code 2 --python scripts/test_roots.py
```

Inspect evaluated branch lengths and shared junctions. This does not model biology, physical soil mechanics, root health, or final aesthetic quality.
