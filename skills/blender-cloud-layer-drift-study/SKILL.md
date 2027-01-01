---
name: blender-cloud-layer-drift-study
description: Build original layered stylized Blender cloud meshes at different altitudes with independently keyed lateral drift rates and measurable relative movement. Use for synthetic cloud-motion prototypes, not meteorological simulation, weather forecasts, or editing existing projects.
---

# Cloud layer drift study

Create two to four original stylized groups of rounded cloud lobes, each authored as a distinct mesh at a fixed altitude and depth. The entire mesh of each layer translates laterally at an independently prescribed rate. The upper layers travel farther than the lower layers by an explicit artistic increment. Tests measure actual evaluated displacement and unchanged altitude. This is a small atmosphere animation study, not weather, fluid dynamics, parallax calibration, or meteorological simulation.

Tested on Blender 4.3.2. Specify 24–120 frames, 2–4 layers, base lateral drift .25–.80 world units, and altitude gap .4–.8 units. Layer i (zero-indexed) moves base_drift × (1 + .45 × i). The drift begins and ends with cubic easing.

Use a fresh background factory-startup session and explicitly authorize a new synthetic scene. Do not open an existing project. No files are written by default.

```bash
blender --background --factory-startup --threads 2 --python-exit-code 2 --python scripts/build_clouds.py -- --create-blank-test-scene --frames 49 --layers 3 --base-drift .55 --altitude-gap .65
```

Append --render-demo --output-dir NEW_DIRECTORY for three 96×96 fixed-camera previews (Cycles CPU, two threads, eight samples), or --save-blend --output-dir NEW_DIRECTORY for a new animated .blend. The directory must not exist. Run:

```bash
blender --background --factory-startup --threads 2 --python-exit-code 2 --python scripts/test_clouds.py
```

Inspect actual layer displacement and rendered frames. These synthetic motions do not establish wind speeds, cloud formation, atmospheric conditions, or final image quality.
