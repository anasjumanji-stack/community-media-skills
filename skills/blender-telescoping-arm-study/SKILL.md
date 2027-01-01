---
name: blender-telescoping-arm-study
description: Create an original nested rectangular Blender telescoping prop with anchored base, bounded overlapping sections and keyframed reach/retraction. Use for local cartoon mechanism animation and evaluated end-effector blocking without mechanical simulation.
---

# Blender telescoping arm study

Create an independent, stylized nested rectangular prop whose inner stages extend and retract along +X. The base stays anchored, the nominal sleeve overlap stays within a declared limit, and an end-effector empty gives the actual evaluated reach. This is a visual kinematic prototype, not a structural actuator design, collision solver, load calculation, manufacturing specification or engineering validation.

Add the local scripts folder to Blender's Python import path, then:

```python
from telescope import create_telescope_study
study = create_telescope_study(bpy.context.collection, name="TelescopeStudy",
    base_length=1.4, width=.40, min_overlap=.20, reach_fraction=.85,
    frame_start=1, frame_end=96, hold_fraction=.2)
```

Pass an explicit local collection. Only uniquely named new objects, meshes, materials and actions are created. Conflicting names are rejected; existing objects/scene settings/camera/frame range are untouched.

Bounds: opaque ASCII name 1–40 characters; base length .3–4 units; cross-section width .12–1.2 units (not greater than base length); minimum overlap .15–.45 measured as fraction of base length; requested reach fraction .2–1 of available extension; frames 1–100000 with span 24–360; hold fraction .1–.4. Middle and inner section lengths are .82 and .69 times base length. Sections start just inside their parent and move along local +X, with offsets limited so the nominal shared interval is at least the specified overlap.

Outer and middle sleeves are hollow square-profile mesh tubes with nominal nested cross-section clearance; the inner segment is solid. The authored dimensions provide visual fit only, not collision checking, actual tolerance, bearing/support or force constraints. The empty at the inner tip is the end effector; use its evaluated world position to check reach and timing. Smoothstep extension → hold → retraction is sampled each frame. The base and both translation axes are fixed; the camera is not moved.

Test actual evaluated center positions and overlap over sampled frames. Check final prop contact, clipping, collision and framing in the target scene. The study does not establish engineering suitability or cinematic quality. Do not replace an existing prop unless authorized.

Run isolated tests:

```bash
blender -b -t 2 --python-exit-code 1 -P tests/test_telescope.py
```
