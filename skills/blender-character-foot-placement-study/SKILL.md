---
name: blender-character-foot-placement-study
description: Create an original synthetic Blender two-link toy leg with fixed pelvis and geometric inverse foot placement between explicit step-platform targets. Use for local cartoon contact blocking, distinct from cyclical walking or jumping.
---

# Blender character foot placement study

Create an independent stylized single articulated leg, anchored pelvis proxy, and two stationary platform markers. The foot travels from the first marker to a raised or level second step. Geometric two-link joint placement is solved from explicit planar foot targets. This is an animation contact study, not human biomechanics, rehabilitation or exercise guidance, a physical balance model, collision/foot pressure solver, full character rig, or a claim about natural walking.

Add the local scripts folder to Blender Python's import path:

```python
from foot_placement import create_foot_study
study = create_foot_study(bpy.context.collection, name="FootStudy",
    scale=1.0, forward=.38, step_height=.12, lift=.13,
    frame_start=1, frame_end=81)
```

Use an explicit local collection. Only uniquely named new objects, meshes, materials and actions are created. Conflicts are rejected; existing artwork, lights, camera and scene frame range/settings are untouched.

Bounds: new opaque ASCII name 1–40 characters; scale .4–2; forward distance .25–.68 figure-scale units in -Y; step height 0–.24 and additional flight clearance .06–.28 figure-scale units; frames 1–100000 with span 36–240. The two rigid segment lengths are each .42 × scale. The fixed hip is at Z=.78 × scale. The foot is held horizontal by relative ankle compensation. The foot contact empty lies at the midpoint of the sole's lowest surface.

The foot path holds at the first marker, lifts through a smoothstep horizontal progression with parabolic additional clearance over the interpolated platform height, then settles at the second marker. The solver computes planar hip and knee angles from the distance to each desired ankle target; the bend branch is consistent. Every planned frame is checked before object creation; targets too near the joint singularity or beyond the two-link reach are rejected rather than clamping or stretching the leg. Explicit start/end platforms are stylized rectangular markers, not automatically collision-aware terrain.

Review actual evaluated sole-contact position, fixed pelvis, link lengths, horizontal foot orientation and endpoint contact. The sampled linear interpolation approximates the planned path between integer frames. The path is not guaranteed clear of platform edges or other objects; inspect final scene intersections and use a dedicated authorized character rig for real animation. This study does not prove natural human motion or cinematic quality.

Run isolated tests:

```bash
blender -b -t 2 --python-exit-code 1 -P tests/test_foot.py
```
