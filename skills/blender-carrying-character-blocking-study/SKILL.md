---
name: blender-carrying-character-blocking-study
description: Create a new original synthetic Blender walking character carrying a small prop with both articulated arm endpoints fixed to explicit prop-side contact points. Use for local cartoon carrying/prop continuity blocking, distinct from a handoff or free walk.
---

# Blender carrying character blocking study

Create an independent toy-like articulated figure carrying a box proxy during a short authored walk. Both hand joints follow exact fixed contact points on the prop; the arms are independently linked through shoulder and elbow pivots. This is not a human scan, grip-strength or load model, anatomical IK, physically correct walking, collision solver or an established character replacement.

Add the local scripts folder to Blender Python's import path and call:

```python
from carrying import create_carry_study
study = create_carry_study(bpy.context.collection, name="CarryStudy",
    scale=1.0, distance=1.0, cycles=2, stride_degrees=21,
    frame_start=1, frame_end=81)
```

Pass an explicit local collection. New uniquely named objects, meshes, materials and actions only are created; conflicts are rejected. Existing artwork and scene settings, frame range, lighting and cameras are untouched.

Bounds: opaque ASCII name 1–40 characters; figure scale .4–2; distance .2–3 Blender units; integer stride cycles 1–6; stride angle 12–28 degrees; frames 1–100000, span 36–240. Each cycle must have at least eight samples, and distance per cycle at most .9 times scale. The figure walks along -Y. Prop size and arm lengths are authored as part of the new proxy rather than inferred from existing artwork.

The box and its side-contact empties are parented to the root; shoulder/elbow/hand pivot chains have separate geometry and endpoints. Their fixed relative positions make contact exact throughout the walk; the prop is **not** independently moving or exchanged. Leg angles alternate with a sinusoidal cycle; foot compensation maintains horizontal soles, and the root height is computed from the lowest foot at each integer frame. This is simplified blocking with possible foot slide and no obstacle/weight/hand pressure calculation, not a fully planted natural gait.

Inspect actual evaluated hand and matching box contact coordinates at sampled frames, target reach, leg pose, clearance, body/prop silhouette and final composition. The fixed contacts do not prove realistic gripping or a completed production animation.

Run in a fresh synthetic background Blender process:

```bash
blender -b -t 2 --python-exit-code 1 -P tests/test_carry.py
```
