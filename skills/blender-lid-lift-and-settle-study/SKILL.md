---
name: blender-lid-lift-and-settle-study
description: Create an original Blender pot and removable lid with vertical lift, tilt, lower and settled rest animation, checking measured clearance above the stationary rim. Use for local prop interaction blocking, distinct from a hinged door.
---

# Blender lid lift and settle study

Create an independent stylized pot and removable lid proxy. The lid rises vertically, tilts above the rim, returns to level, lowers, and settles. The pot stays stationary. This is authored kinematic blocking, not a collision/physical dynamics solver, seal/grip model, cooking safety recommendation, or claim about a real product.

Add the skill's scripts folder to Blender's Python import path and call:

```python
from lid import create_lid_study
study = create_lid_study(bpy.context.collection, name="LidStudy",
    radius=.50, pot_height=.65, wall=.055,
    lift=.50, tilt_degrees=25, frame_start=1, frame_end=96)
```

Use an explicit local collection. Unique new mesh, objects, materials and actions only are created. Existing art, camera and scene settings are not changed. Conflicting names are rejected.

Bounds: opaque ASCII name 1–40 characters; outer pot radius .15–1.2 units; pot height .15–2; wall .02–.12 units, at most 20% radius and pot height; minimum requested lift clearance .10–1.5 units; tilt 10–45 degrees; frames 1–100000 and span 32–360.

The pot is an original hollow lathed shape with a horizontal rim. The lid has a closed shallow dome/disc and a separate raised knob, parented to a new lid pivot. Pose beats: rest, rise to clearance, tilt, hold, level, lower, settle. Lift is the minimum modeled disc clearance above the rim, not a center translation distance. At each integer frame the lowest rotated lid vertex is computed; the pivot height is adjusted so the actual modeled lid disc remains above the rim before being lowered. Explicit rest frames have zero modeled clearance. The lid has no adopted external prop or grip animation. Subframe interpolation can slightly approximate clearance; check it for the final shot.

The geometric clearance is relative to the horizontal rim plane only; it is not collision detection, real contact sealing or a model of heat/steam. Inspect actual evaluated vertices, pot position, silhouette, and any other objects or hands in the final scene. The test does not prove finished cinematic quality.

Run isolated synthetic tests:

```bash
blender -b -t 2 --python-exit-code 1 -P tests/test_lid.py
```
