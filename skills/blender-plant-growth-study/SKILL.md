---
name: blender-plant-growth-study
description: Author an original synthetic Blender seed/soil and plant emergence animation with growing stem shape keys, opening seed halves, and articulated unfolding leaf meshes. Use to prototype visible plant-growth motion in a new scene, not to edit existing projects or simulate biology.
---

# Blender plant growth study

Create a small original clay-like plant in soil with actual geometric changes: the stem emerges from a modeled seed, seed halves separate, and two leaf meshes grow and unfold on distinct articulated hinges. The stem and leaf outlines change through shape-key interpolation as well as object animation; a fixed camera can demonstrate the changes without zooming.

This is an illustrative, synthetic geometry study tested on Blender 4.3.2, not a biological model, timelapse of a real plant, or guarantee of cinematic quality. Growth timing and proportions are artistic choices.

1. Choose explicit total frames (24–240), full stem height (.75–2.5 world units above the soil), and leaf span (.2–1.0 world units). The start is a seed/buried short stem; middle is an emerged partially grown stem and opening leaves; end is a taller stem with both leaves unfolded.
2. Launch Blender in a fresh background factory-startup session, explicitly authorizing a new synthetic scene. Never pass an existing .blend file. The helper modifies only its new scene and does not write files by default.

```bash
blender --background --factory-startup --threads 2 --python-exit-code 2 --python scripts/build_growth.py -- --create-blank-test-scene --frames 73 --height 1.6 --leaf-span .65
```

To save a reusable new animated .blend, append --save-blend --output-dir NEW_DIRECTORY. To render three tiny fixed-camera proof frames, append --render-demo --output-dir NEW_DIRECTORY. The directory must not exist; saving and rendering are opt-in. Preview renders use Cycles CPU, at most two threads, 96×96 pixels, eight samples and an explicit fixed camera. No image, media, scene, or model is imported.

Run the included actual geometric and rendered-preview tests:

```bash
blender --background --factory-startup --threads 2 --python-exit-code 2 --python scripts/test_growth.py
```

Review evaluated geometry (stem height and leaf unfolding) and distinct fixed-camera preview frames. Do not interpret the synthetic motion as scientifically accurate or assume the study proves quality in another project.
