---
name: blender-gear-mesh-ratio-study
description: Create a new original Blender pair of stylized toothed gears with explicit opposing rotations and declared tooth-count speed ratio. Use for local animation timing, diagrams and visual transmission studies without downloaded models or physical collision simulation.
---

# Blender gear mesh ratio study

Create two new stylized external spur-gear proxies with fixed centers and opposing keyframed rotation. This is an **authored ideal kinematic ratio**, not a precision gear design, involute calculation, physical contact solver, torque/load analysis, machining model or engineering validation. The simplified visible tooth surfaces can intersect; do not infer real meshing, strength or safety from the animation.

Import `scripts/gear_ratio.py` in Blender Python after adding the skill's scripts folder to the import path. Use an explicit local collection. The helper creates only new uniquely named mesh objects, materials and actions; existing objects/data, camera and scene settings are not changed. Conflicting names are rejected.

```python
from gear_ratio import create_gear_study
study = create_gear_study(bpy.context.collection, name="GearStudy",
    teeth_driver=16, teeth_driven=24, tooth_scale=.12,
    thickness=.18, turns=1.25, frame_start=1, frame_end=96)
```

Bounds: opaque ASCII name 1–40 characters; integer teeth 8–48 per gear; tooth scale .03–.30 units (a visual pitch-radius scale); thickness .04–.45; signed driver turns -4..4 with absolute value at least .125; frame range 1–100000 and span 12–360. Tooth passage per frame is limited to avoid very fast under-sampled animation. No external models or texture assets are required.

The nominal pitch radii are tooth_scale × tooth_count / 2. Centers are separated by their sum on X, at Z=0; gears rotate around local Z. The driver begins at 0 and the driven begins with a nominal opposing gap phase. Angular changes obey driven angle change = -driver angle change × driver tooth count / driven tooth count. Direct Euler keys retain multi-turn angles; both are linearly interpolated. Original marked alternating colors help inspect angular changes. The radial tooth trapezoids are decorative, not involute profiles nor collision-checked.

Verify the actual evaluated center positions, signed angle changes and ratio across the timeline. Inspect final silhouettes, overlap and any scene-specific interactions separately. Never use this proxy to infer machine behavior or engineering suitability.

Run isolated tests:

```bash
blender -b -t 2 --python-exit-code 1 -P tests/test_gears.py
```
