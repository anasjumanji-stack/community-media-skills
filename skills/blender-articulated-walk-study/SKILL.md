---
name: blender-articulated-walk-study
description: Build an original primitive articulated two-leg walking study with independent root, hip, knee and ankle animation and explicit planted/swing-foot targets in a new Blender scene. Use to prototype grounded steps, not to retarget, edit existing characters, or assert realistic gait quality.
---

# Blender articulated walk study

Create an original, unbranded geometric mannequin and a deterministic alternating-leg walk in a fresh synthetic scene. The root advances along +X; the legs are independently animated at hip, knee, and ankle joints. Each stance foot uses a fixed world-space ankle target at sole height while the opposite foot swings forward and lifts, and both feet touch the ground at step boundaries. A two-link analytical solution computes the joint angles. Inspect actual evaluated contact positions rather than assuming a visually plausible walk is grounded.

This is an educational planar kinematic study tested on Blender 4.3.2, not a rigged branded character, physical simulation, clinical model, or guarantee of natural gait. Contact is verified at integer animation frames; no exact continuous subframe or uneven-ground contact is asserted. The foot orientation remains horizontal and the pelvis has a small periodic vertical motion.

Choose an explicit step count (2–16), step length (0.15–0.60 world units), swing lift (0.04–0.23 units), and frames per step (8–48). The character proportions are fixed and the helper refuses unachievable joint targets. Use a fresh background factory-startup session, never an existing Blender project. Explicitly authorize the new synthetic scene. No file is written unless requested.

```bash
blender --background --factory-startup --threads 2 --python-exit-code 2 --python scripts/build_walk.py -- --create-blank-test-scene --steps 4 --step-length 0.45 --lift 0.16 --frames-per-step 12
```

To save the actual new scene and its animated character, append --save-blend --output-dir NEW_DIRECTORY. To render three tiny preview poses, append --render-demo --output-dir NEW_DIRECTORY. The demo adds fixed area lights and a camera to the new synthetic scene; renders use Cycles CPU, two threads, 96×96 pixels and eight samples. The directory must not exist; the helper refuses existing paths, existing projects and duplicate scene names.

Run the actual scene/pose and optional preview tests in an independent factory-startup process:

```bash
blender --background --factory-startup --threads 2 --python-exit-code 2 --python scripts/test_walk.py
```

Check stance-foot anchor positions, swing-foot clearance, joint transforms and root motion before adapting the concept to separately authorized artwork. The script never imports or modifies an existing character, project, or asset.
