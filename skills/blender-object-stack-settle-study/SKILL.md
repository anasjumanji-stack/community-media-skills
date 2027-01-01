---
name: blender-object-stack-settle-study
description: Build an original synthetic Blender stack of independently keyed boxes that lower and rebound to prescribed resting heights. Use to prototype settling and validate integer-frame floor contact and vertical spacing, not as a physics solver or collision prediction.
---

# Object stack settle study

Create a flat synthetic floor and a stack of original beveled boxes. Each box lowers in sequence to a prescribed height, makes a small stylized rebound, then settles. Boxes retain nonnegative gaps from the floor and neighboring boxes at all integer keyframes; actual evaluated bounding vertices can be checked using the bundled tests.

This is deterministic kinematic animation tested on Blender 4.3.2, not a rigid-body or collision solver. It does not guarantee subframe contacts, arbitrary object shapes, friction, rotation, actual impacts, or stability of a real stack.

Choose 2–8 boxes, individual box height .14–.60 world units, lowering distance .08–.70 units, 8–40 frames per box, and rebound fraction .05–.25. The boxes are horizontally aligned and settle from bottom to top, using explicitly calculated resting positions.

Use a fresh background factory-startup session and explicitly authorize a new synthetic scene. Never open an existing .blend. No files are written by default.

```bash
blender --background --factory-startup --threads 2 --python-exit-code 2 --python scripts/build_stack.py -- --create-blank-test-scene --count 4 --box-height .36 --lift .50 --frames-per-box 12 --rebound-fraction .15
```

Append --render-demo --output-dir NEW_DIRECTORY for three 96×96 fixed-camera preview frames (Cycles CPU, two threads, eight samples), or --save-blend --output-dir NEW_DIRECTORY to save the new animated .blend. Both may be requested together. The directory must not exist. Test with:

```bash
blender --background --factory-startup --threads 2 --python-exit-code 2 --python scripts/test_stack.py
```

Check actual evaluated spacing, final floor contact and box-to-box contact before adapting the technique to separately authorized artwork. Do not interpret a clean integer-frame test as a physical simulation or generalized collision guarantee.
