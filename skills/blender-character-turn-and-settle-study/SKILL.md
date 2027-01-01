---
name: blender-character-turn-and-settle-study
description: Create an original synthetic Blender toy figure with anchored pelvis and planted base, head-led torso turn, independent arm lag and settled pose. Use for local cartoon reaction blocking without walking, tracking, or biomechanical rotation simulation.
---

# Blender character turn and settle study

Create an independent stylized figure whose lower body remains fixed while head and torso perform an authored upper-body turn, with anticipation, arm lag and settle. This is a **step-free stylized torso pivot**, not a whole-body foot pivot, biomechanics, natural human performance, motion capture, joint safety guidance, or a collision solver. It does not modify a user's existing character.

Add the local skill scripts folder to Blender Python's import path:

```python
from turn_settle import create_turn_study
study = create_turn_study(bpy.context.collection, name="TurnStudy",
    scale=1.0, turn_degrees=40, frame_start=1, frame_end=81)
```

Pass an explicit local collection. Only uniquely named new objects, meshes, materials and actions are created. Existing art, lighting, camera, frame range and settings are unchanged; name conflicts are rejected.

Bounds: name opaque ASCII 1–40 characters; scale .4–2; signed turn angle -60..60 degrees with absolute magnitude ≥15; frame start/end 1–100000 with span 36–240. The pelvis/root and both feet stay fixed. Local forward is -Y; positive yaw about Z turns toward +X.

The authored beat sequence is neutral, head-led anticipation with small torso counter-turn, partial torso follow, torso overshoot and arm lag, settle at target yaw. Head world yaw is independently authored and converted to relative torso yaw; arms have distinct local lag angles and return toward their rest posture. Smoothstep is sampled each frame. The lower body is deliberately static; no foot release, traction, anatomical twist constraints or natural full-body balance is simulated.

Verify actual evaluated world forward vectors and feet transforms: head should anticipate torso, torso should overshoot slightly then settle, arms should exhibit independent pose lag, and the lower-body base should not move. Check the actual character, prop intersections, camera, and visual story before relying on the motion. The study does not prove natural human movement or final cinematic quality.

Run isolated tests:

```bash
blender -b -t 2 --python-exit-code 1 -P tests/test_turn.py
```
