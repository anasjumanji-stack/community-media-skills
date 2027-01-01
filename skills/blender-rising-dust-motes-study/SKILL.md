---
name: blender-rising-dust-motes-study
description: Build an original Blender synthetic rising dust-mote field with deterministic staggered visibility, lateral wind drift, and bounded particle displacement. Use to prototype a visible drifting atmosphere, not to simulate real aerosols, health effects, or fluid transport.
---

# Rising dust motes study

Create small original emissive geometric motes whose positions follow deterministic, bounded rising and lateral drifting paths. A staggered visibility schedule and a keyed scale envelope make particles appear and disappear in an authored way. This is an atmospheric animation study, not a particle physics solver, aerosol simulation, scientific exposure model, or guarantee of natural motion.

Tested on Blender 4.3.2. Specify 24–120 frames, 8–40 motes, a random seed (0–65535), maximum vertical travel .30–.90 units, nominal lateral drift .15–.50 units, and mote radius .012–.045 units. Each mote has an individual fixed seed-derived starting position, phase and active lifetime. The prescribed paths remain within bounds, and visibility is explicitly keyed at integer frames.

Use a fresh background factory-startup session with explicit synthetic scene authorization. Never open an existing project. No files are written by default.

```bash
blender --background --factory-startup --threads 2 --python-exit-code 2 --python scripts/build_motes.py -- --create-blank-test-scene --frames 49 --count 24 --seed 417 --lift .65 --drift .35 --radius .04
```

Append --render-demo --output-dir NEW_DIRECTORY for three 96×96 fixed-camera previews (Cycles CPU, two threads, eight samples), or --save-blend --output-dir NEW_DIRECTORY for a new animated .blend. The directory must not exist. Run actual evaluated path and visibility tests:

```bash
blender --background --factory-startup --threads 2 --python-exit-code 2 --python scripts/test_motes.py
```

Inspect the actual integer-frame visibility and positions; do not infer aerodynamic behavior, smoke concentration, physical opacity, particle chemistry, or artistic quality.
