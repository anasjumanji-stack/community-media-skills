---
name: blender-jumping-character-blocking-study
description: Create a new original synthetic Blender character proxy with articulated crouch, launch, airborne tuck, landing and recovery poses, explicit contact beats and evaluated floor clearance. Use for local cartoon animation blocking rather than physics or human mocap.
---

# Blender jumping character blocking study

Create an independent, simple articulated figure performing a vertical stylized jump with clear pose beats. This is not biomechanics, motion capture, a natural-human jump model, inverse kinematics, collision simulation, a character replacement, or a physical safety claim.

Add the local scripts folder to Blender's Python import path; then call:

```python
from jumping import create_jump_study
study = create_jump_study(bpy.context.collection, name="JumpStudy",
    scale=1.0, height=.55, crouch_degrees=38, frame_start=1, frame_end=81)
```

The explicitly selected local collection receives only new uniquely named proxy objects, geometry, materials and actions. Existing artwork, cameras and frame range/settings are unchanged. Name conflicts are rejected.

Bounds: name ASCII opaque 1–40 characters; figure scale .4–2 units multiplier; airborne foot-clearance peak .08–2 units; crouch angle 20–50 degrees; frames 1–100000 with span 36–240. Pose beats are neutral, crouch, launch, airborne tuck, land, absorbing crouch, recovery. Returned contact frames identify launch and landing; prior and subsequent frames retain ground contact. The jump is in place along world Z.

The two symmetric legs are two equal-length rigid links with mirrored knee compensation that leaves the feet horizontal. Root height equals the leg pose's vertical extent plus foot thickness plus a parabolic flight clearance. The pose animation uses smoothstep between explicit beats; positions, joints and foot compensation are sampled each frame. Torso and arm pivots have independent pose changes, not just vertical object movement. This simplified figure does not model exact muscle dynamics, foot pressure, momentum, individual asymmetry or collision with environment. Review subframes and floor/furniture interference before using in a shot.

Inspect actual evaluated foot vertices for floor contact before launch and after landing, and actual pose changes of the knees/arms/root during flight. A synthetic block study does not establish natural human motion or completed cinematic quality. Do not overwrite an established user's character rig.

Run isolated tests:

```bash
blender -b -t 2 --python-exit-code 1 -P tests/test_jump.py
```
