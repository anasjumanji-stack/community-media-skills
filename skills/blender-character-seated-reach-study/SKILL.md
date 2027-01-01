---
name: blender-character-seated-reach-study
description: Create an original synthetic Blender seated figure leaning toward a declared prop contact point with geometric two-link arm reach and return while keeping the pelvis fixed. Use for local cartoon contact blocking, distinct from walking, handoff or generic arm arc.
---

# Blender seated reach study

Create an independent stylized seated figure, simple chair proxy, and declared prop contact marker. The pelvis remains fixed; torso leans forward as a two-link arm reaches the point, holds, and returns to a resting pose. This is planar animation blocking, not human biomechanics, rehabilitation, ergonomic advice, natural motion capture, full-body balance or collision simulation.

Add the local scripts folder to Blender Python's import path:

```python
from seated_reach import create_seated_reach
study = create_seated_reach(bpy.context.collection, name="SeatedStudy",
    scale=1.0, target=(.65,.78), lean_degrees=20,
    frame_start=1, frame_end=96)
```

Use an explicit local collection. The module creates only uniquely named new objects, meshes, materials and actions, rejects conflicts, and does not change existing artwork, lights, camera or scene frame range/settings.

Bounds: new opaque ASCII name 1–40 characters; scale .4–2; target is an explicit pair (forward distance, height) in figure-scale units, forward .45–1.10 in -Y, height .55–1.2; lean angle 8–26 degrees; frames 1–100000 and span 36–240. The fixed pelvis is Z=.50 × scale, shoulder relative to torso Z=.38 × scale, arm link lengths .32 and .30 × scale. The new prop marker is stationary, with a simple separate prop proxy beneath it.

Pose beats: seated rest, anticipation lean, extend to declared contact, hold, return, settle. Torso tilt and hand target interpolate with smoothstep. At every integer frame inverse planar geometry solves shoulder and elbow angles relative to the tilted torso. The entire authored path is validated **before creating any objects**; unreachable or near-singular targets are rejected, rather than stretching links or clamping the desired contact. The hand is the actual evaluated endpoint empty, not a claim of finger-grip contact. The torso and arm are simplified props and the seated legs are static.

Verify the actual hand endpoint against the declared path and marker, fixed pelvis, unchanged segment lengths, and return pose. Linear key sampling approximates the path between integer frames. Check collisions with chair, body, prop, feet and other objects in the actual scene; this helper is not an obstacle solver, balance model or proof of realistic movement.

Run isolated tests in a fresh background Blender process:

```bash
blender -b -t 2 --python-exit-code 1 -P tests/test_seated.py
```
