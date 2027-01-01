---
name: blender-ribbon-follow-study
description: Build an original continuous synthetic Blender ribbon whose mesh sections follow an animated driver along explicitly delayed path samples. Use to prototype visible following lag and connected geometry; not for cloth simulation, collision, or existing project modification.
---

# Ribbon follow study

Create an original moving driver and a connected ribbon strip. The driver follows a deterministic wavy path. Each successive ribbon section samples the same path at a fixed integer-frame delay, producing visible trailing motion. Neighboring segments share their edge vertices in one continuous mesh. The ribbon deforms via actual keyed mesh shapes, rather than a camera movement or a sequence of static disconnected pieces.

Tested on Blender 4.3.2. Choose 24–120 frames, 6–24 segments, lag 1–4 frames per section, travel 1–4 world units, wave amplitude .12–.65, and ribbon width .08–.28. The path exists before frame one to provide synthetic initial trailing history; the study does not derive this history from a real scene. It is a prescribed geometric study, not cloth, rope, collision, simulated tension or length conservation.

Use a fresh background factory-startup session with explicit authorization for a new scene. Never open an existing Blender file. No files are written by default.

```bash
blender --background --factory-startup --threads 2 --python-exit-code 2 --python scripts/build_ribbon.py -- --create-blank-test-scene --frames 49 --segments 12 --lag 2 --travel 2.6 --amplitude .36 --width .18
```

Append --render-demo --output-dir NEW_DIRECTORY to render three 96×96 fixed-camera preview frames using Cycles CPU, two threads and eight samples. Append --save-blend --output-dir NEW_DIRECTORY to save the new animated project. The directory must not exist. Run actual evaluated geometry and lag tests:

```bash
blender --background --factory-startup --threads 2 --python-exit-code 2 --python scripts/test_ribbon.py
```

Verify actual section center positions, shared mesh topology, width and delay against the prescribed driver. The measurement does not prove real material motion, absence of self-intersections, quality, or applicability to other paths.
