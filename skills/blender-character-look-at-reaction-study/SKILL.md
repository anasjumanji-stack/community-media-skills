---
name: blender-character-look-at-reaction-study
description: Create an original Blender toy character with fixed torso, independently keyed head yaw/pitch and eye direction toward two explicitly declared synthetic prop targets. Use for local gaze/reaction blocking rather than pointing, walking, motion capture or identity modeling.
---

# Blender character look-at reaction study

Create an independent simplified face/torso proxy that notices a first declared target, shifts attention to a second, holds each gaze and settles to neutral. The torso is anchored; head and eye pivots animate separately. This is **authored gaze blocking**, not eye tracking, facial recognition, anatomical eye mechanics, photoreal acting, behavior inference or a character replacement.

Add the local scripts folder to Blender Python's import path:

```python
from look_at import create_look_study
study = create_look_study(bpy.context.collection, name="LookStudy",
    scale=1.0, target_a=(-.85,-2.2,1.35), target_b=(.9,-2.0,1.65),
    frame_start=1, frame_end=96)
```

Use an explicit local collection. New uniquely named objects, mesh data, materials and actions only are made; name conflicts are rejected. Existing artwork, frame range, lights and cameras remain unchanged.

Bounds: opaque ASCII name 1–40 characters; scale .4–2; each target is an explicit (X,Y,Z) triple in figure-scale units, X [-1.4,1.4], Y [-3.5,-.8], Z [.75,2.2]. Targets must be more than 12 degrees apart as viewed from the head pivot; desired head yaw magnitude at most 55 degrees, pitch at most 30 degrees. Frame start/end 1–100000, span 48–240. Two original colored spheres mark the declared synthetic target points; no existing subject is moved or tracked.

Head forward is local -Y. The anchored torso's head pivot is at Z=1.10 × scale. Explicit yaw around Z and pitch around local X point the held head direction toward each marker. Smoothstep between pose beats creates a neutral → A → hold → B → hold → neutral study. Eye globes and pupils are attached to separate pivots; their local direction toward interpolated targets anticipates the head transition and is limited to ±23 degrees yaw and ±18 degrees pitch. During held beats the two individual eye directions are aimed at their target when within the limits. This is simplified spherical eye graphics, not an anatomically simulated gaze or pupil/eyelid model. Do not infer emotion, intent or attention in real people.

Inspect actual evaluated head and eye forward vectors at hold beats and during transitions; verify torso remains anchored. Check face visibility, target placement, actor interaction, camera and occlusion in the intended scene. A synthetic geometry test does not establish realistic performance or cinematic quality.

Run isolated tests:

```bash
blender -b -t 2 --python-exit-code 1 -P tests/test_look.py
```
