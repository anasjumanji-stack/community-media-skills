---
name: blender-articulated-hand-curl-study
description: Create an original synthetic four-finger toy glove with fixed palm, independently keyed three-link fingers and evaluated fingertip reach/contact-proxy distances. Use for local cartoon grasp-pose blocking without human scans or medical hand modeling.
---

# Blender articulated hand curl study

Create a simplified four-finger glove proxy whose palm remains fixed while three linked joints per finger curl, hold, and reopen with staggered timing. There is no anatomically modeled thumb or real hand likeness, grip/force model, medical biomechanics, collision solver, or natural hand-performance claim.

Add the skill's scripts folder to Blender Python's import path:

```python
from hand_curl import create_hand_curl
study = create_hand_curl(bpy.context.collection, name="GloveStudy",
    scale=1.0, curl_strength=.85, stagger_frames=2,
    frame_start=1, frame_end=81)
```

Use an explicit local collection. New uniquely named objects, meshes, materials and actions only are created. Conflicting names are rejected and existing artwork, camera, lighting, frame range and settings are not modified.

Bounds: opaque ASCII name 1–40 characters; scale .4–2; curl strength .60–1; stagger integer 0–4; frames 1–100000, span 36–240. Every finger must retain at least four frames for curl and reopen phases. The palm is a simple rounded proxy. Four independently keyed three-link fingers have slightly different lengths. Local +Z is the extended axis and positive X rotation curls toward -Y. Each finger has an actual evaluated tip empty and fixed target proxy marker derived from its authored fully curled pose. This marker is a geometric endpoint witness, **not a real palm/prop surface, grip, touch force or collision claim**.

The fingers curl in staggered phases, hold the specified pose and reopen. Smoothstep timing is sampled at each integer frame. At the common hold window, each tip is expected to reach the fixed proxy point. Review actual evaluated tip distances, palm invariance, link lengths, timing, clipping and final prop contact separately. Do not infer anatomically realistic hand mechanics or cinematic quality.

Run isolated tests:

```bash
blender -b -t 2 --python-exit-code 1 -P tests/test_hand.py
```
