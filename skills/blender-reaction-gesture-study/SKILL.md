---
name: blender-reaction-gesture-study
description: Build an original Blender toy figure reacting then pointing toward an explicitly declared planar target, with body anticipation, held pointing direction and return to rest. Use for local cartoon reaction-blocking studies rather than generic hand arcs or human tracking.
---

# Blender reaction gesture study

Create a new independent stylized figure that notices a declared target, leans in anticipation, points, holds its direction, and settles to rest. This is a simplified planar joint study, not human mocap, natural emotion detection, a complete character rig, anatomical IK, or realistic behavior.

Add the local scripts folder to the Blender Python import path:

```python
from reaction import create_reaction_study
study = create_reaction_study(bpy.context.collection, name="ReactionStudy",
    scale=1.0, target=(2.3,1.4), frame_start=1, frame_end=96)
```

Pass an explicit local collection. Only unique new objects, meshes, materials and actions are made; conflicts are rejected. Existing artwork, cameras and scene frame range/settings are untouched.

Bounds: opaque ASCII name 1–40 characters; scale .4–2; target is an explicit pair (X,Z) in figure-scale units with X 1.3–3.6 and Z .65–2.4; Y is zero; frame range 1–100000 and span 36–240. A small original marker indicates the declared target; it is not an existing object or an external tracked subject. No target movement is inferred. Character root is fixed. One two-link arm is parented to the torso; the local +X pointing axis on its hand aims at the declared target through the hold. The arm extends straight for that aim, rather than simulating natural elbow or finger dynamics.

Pose beats: neutral, backward body anticipation, forward point and hold, settle, neutral. Smoothstep values drive torso and shoulder/elbow keys for every integer frame. The pointing direction is computed from the current shoulder world position and target, adjusted for body tilt. Rest and transition angles are authored; only the point hold is designed to align exactly. The target lies beyond the hand in the declared plane. Camera and lighting are independent.

Inspect the actual evaluated hand local +X direction relative to the target and body orientation at anticipation, hold and settle. Check the figure's visual legibility, contact, collision, and scene-specific story timing before integrating. This is not a realistic reaction or final cinematic-quality claim.

Run isolated tests:

```bash
blender -b -t 2 --python-exit-code 1 -P tests/test_reaction.py
```
