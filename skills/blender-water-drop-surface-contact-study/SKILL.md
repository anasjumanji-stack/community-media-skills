---
name: blender-water-drop-surface-contact-study
description: Build an original synthetic Blender droplet contact pose study with volume-like flattening, small rebound, and a spreading surface-ring cue. Use to prototype visible deformation at a water surface; not for simulating fluids or reproducing a real droplet.
---

# Water-drop surface contact study

The original geometric droplet begins in contact with a flat stylized water surface, compresses and spreads, rebounds briefly, then returns to its contact pose. Keyed scale and vertical position keep the lower mesh point at the water level during compression. A separate expanding ring is an illustrative surface disturbance. This is a deliberately constrained pose study, not a rain trajectory, fluid solver, conservation proof, or physical prediction.

Tested on Blender 4.3.2. Specify 24–120 frames, droplet radius .08–.35 world units, minimum vertical scale .35–.70, and rebound clearance .08–.45 world units. The horizontal scale is the inverse square root of the vertical scale; this preserves the scale product for an ellipsoid, not physical liquid volume in a simulation.

Use a fresh background factory-startup session with explicit new-scene authorization. Never open an existing .blend. No files are written by default.

```bash
blender --background --factory-startup --threads 2 --python-exit-code 2 --python scripts/build_contact.py -- --create-blank-test-scene --frames 49 --radius .24 --flatten .45 --rebound .20
```

Append --render-demo --output-dir NEW_DIRECTORY for three 96×96 fixed-camera poses (Cycles CPU, two threads, eight samples), or --save-blend --output-dir NEW_DIRECTORY for the new .blend. The output directory must not exist; existing projects and files are never intentionally overwritten. Test with:

```bash
blender --background --factory-startup --threads 2 --python-exit-code 2 --python scripts/test_contact.py
```

Inspect evaluated geometry and render frames. The helper verifies integer-frame kinematic contact, does not solve droplet fragmentation, hydrodynamic waves, surface tension, impact forces, or actual fluid interactions.
