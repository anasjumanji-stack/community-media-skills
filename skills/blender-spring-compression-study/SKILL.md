---
name: blender-spring-compression-study
description: Create an original Blender helical spring proxy with fixed base and keyframed compression, release and stretch, measuring end-to-end coil length. Use for local mechanical or cartoon motion blocking without simulation or downloaded assets.
---

# Blender spring compression study

Create a new procedural coiled strip/tube with a stationary base ring and a driven upper end. This is a **kinematic illustration** of length change, not a force, stress, damping, collision, fatigue, safety or engineering solver. Do not use it to predict a real spring's load capacity.

In Blender Python add the local scripts folder to the import path, then call:

```python
from spring import create_spring_study
study = create_spring_study(bpy.context.collection, name="SpringStudy",
    rest_length=1.8, coil_radius=.28, wire_radius=.035, turns=6,
    compressed_ratio=.60, stretched_ratio=1.15,
    frame_start=1, frame_end=96)
```

The explicitly selected local collection receives only new uniquely named mesh, object, material and actions. Existing objects/data and scene settings, frame range, camera and lights are not changed. A name conflict is rejected.

Bounds: opaque ASCII name 1–40 characters; rest length .3–6 units; coil radius .08–1.5; wire radius .008–.12, no more than 25% coil radius; turns integer 2–12; compression length ratio .35–.9; stretch ratio 1.02–1.6; frames 1–100000 with 24–360 span. The minimum nominal coil pitch must exceed 2.5 wire radii, a simple conservative geometry guard, not a collision certification.

The tube has fixed radial size, 24 segments per turn and 10 tube vertices per ring. Two shape keys shift each successive ring in Z proportional to its normalized distance from the bottom: base vertices stay fixed, ring cross section is retained as an authored approximation, and upper ring center reaches the specified length. The sequence is neutral → compress → neutral → stretch → neutral; smoothstep weights are sampled every frame. No physical wire length conservation is implied, and coil orientation/collision is not re-solved during deformation. The new object is at the local origin, with coil axis +Z.

Verify actual evaluated bottom ring and both ring centroids at the compression/stretch beats. Check contact, interference, silhouette and scene-specific timing before incorporation. A geometry test does not establish engineering performance or final cinematic quality.

Run synthetic tests in a fresh background Blender process:

```bash
blender -b -t 2 --python-exit-code 1 -P tests/test_spring.py
```
