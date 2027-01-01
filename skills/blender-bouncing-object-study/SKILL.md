---
name: blender-bouncing-object-study
description: Create a new synthetic Blender bouncing sphere with explicit ground contact frames, keyframed height and bounded squash/stretch. Use for original cartoon prop timing studies without downloads or physics baking.
---

# Blender bouncing object study

Create an independent keyframed sphere above a flat plane. The study is idealized animation blocking, not a physical collision/restitution solver or real-world prediction. It adds no audio or external assets.

Import `scripts/bounce.py` in Blender Python. Pass an explicit local collection. The module creates uniquely named new objects, meshes, materials and actions; it does not change existing art, scene camera, frame range, FPS or settings.

```python
from bounce import create_bounce_study
study = create_bounce_study(bpy.context.collection, name="BounceStudy",
    radius=.30, height=1.0, bounces=3, decay=.58,
    frames_per_bounce=30, squash=.20, stretch=.12, frame_start=1)
```

Add the skill's scripts folder to Python's import path before importing. Name is a new ASCII identifier (1–40 characters). Radius .05–1.5, initial height .05–4 units, bounces 1–6, decay .20–.85, first bounce frames 12–90, squash 0–.30, stretch 0–.20, start frame 1–100000. Each subsequent duration decreases according to the square root of height decay, with at least 8 frames. Returned contact frames define the exact planned floor contacts, including start/end. A final optional plane (default true) is newly created at Z=0.

At each integer frame the flight clearance follows a smooth parabolic arc. Vertical shape scaling has a bounded compression at contacts and stretch around flight transitions; horizontal scale approximately preserves volume. Sphere center Z is the **scaled radius plus clearance**, so squash/stretch cannot push the mathematical sphere through the plane. Linear sampled keys interpolate between integer frames. The polygon surface approximates the sphere; the test checks actual evaluated vertices for floor penetration.

The study returns to the plane in a compressed contact pose, not a final settled neutral pose; add an authorized recovery beat when appropriate. Do not infer real bounce dynamics, collision safety or final animation quality. Review actual contact, scale, camera, timing and intersections in the full scene.

Run isolated tests in a fresh Blender background process:

```bash
blender -b -t 2 --python-exit-code 1 -P tests/test_bounce.py
```
