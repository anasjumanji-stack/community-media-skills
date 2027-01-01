---
name: blender-cloth-sway-study
description: Author a new original Blender fabric strip with a pinned edge and deterministic parametric sway animation using shape keys. Use for lightweight local animation studies of fabric, curtains or flag-like motion without downloaded assets or physics baking.
---

# Blender cloth sway study

Create a new rectangular fabric strip with a static left edge and traveling wave deformations. This is a lightweight stylized motion study, **not** a cloth physics solver, collision simulation, textile scan, decorative flag design, or physically calibrated wind model. Preview it before adapting to scene geometry, lighting, camera, or an existing fabric asset.

## Create a new study

In Blender Python, import `scripts/cloth_sway.py`. The module requires an explicit local collection and creates only a uniquely named mesh, object, material and its new shape keys/action. It does not replace or modify existing artwork, cameras, lights, frame range or render settings.

```python
import sys
sys.path.insert(0, "/path/to/blender-cloth-sway-study/scripts")
from cloth_sway import create_cloth_study
cloth = create_cloth_study(
    bpy.context.collection, name="FabricStudy", seed=21,
    width=2.4, height=1.2, cols=32, rows=16,
    strength=0.12, waves=1.4, cycles=1.5,
    frame_start=1, frame_end=96, key_step=3
)
```

Parameters: opaque ASCII name 1–48 characters; integer seed 0–65535; width/height 0.1–15 Blender units; mesh subdivisions cols 8–96 and rows 4–64 (maximum 6305 vertices); strength 0–0.25 times cloth width; spatial wave count 0.25–3; cycles 0.1–8 over the animation; frames 1–100000 with span 1–600 frames and key step 1–20. The function refuses under-sampled wave geometry or animation. The fabric is created at origin in the local XZ plane, hanging down from Z=0 with left edge X=0. Move the **new** object to an appropriate anchor, but keep the pinned edge aligned with its supporting prop.

The mesh is slightly statically curved; two signed motion keys carry a traveling wave, with an envelope that grows smoothly from the fixed edge. Phase and subtle matte cloth color are deterministic from the seed. Linear sampled keyframes are predictable; use finer sampling and enough frames when needed. Sway deformation alters the mesh itself, not the camera or object transform. It does not simulate gravity, prevent intersections or preserve exact edge lengths, and it adds no thickness or weave texture. Use original additional geometry and appropriate texturing for close shots.

Check evaluated vertices at several frames: pinned edge should be unchanged; interior and free edge should show smooth displacement. Verify actual rendered folds, anchor contact, visibility, intersections, and appropriate timing in the final scene. A synthetic preview does not establish photorealism or final quality.

Run isolated tests in a fresh Blender process:

```bash
blender -b -t 2 --python-exit-code 1 -P tests/test_cloth.py
```

Set `CLOTH_TEST_RENDER_DIR` to an existing empty local folder if you want two tiny fixed-camera synthetic PNGs. The test refuses overwrite, never saves a Blender project, and uses no downloaded assets or external action.
