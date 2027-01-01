---
name: blender-cart-wheel-motion-study
description: Create an original Blender four-wheel cart proxy with translated rigid body and fixed axle spacing, paired wheel rotations following measured travel/radius relation. Use for local prop motion blocking over a flat plane, distinct from a single rolling sphere.
---

# Blender cart wheel motion study

Create a new stylized four-wheel cart rolling along a straight flat route. The body and axles translate rigidly; all wheels rotate about local Y according to ideal rolling angle = traveled distance / nominal radius. This is **kinematic animation blocking**, not actual vehicle dynamics, steering, suspension, friction/traction, collision, axle engineering, loading or safety validation.

Add the skill's scripts folder to Blender Python's import path:

```python
from cart import create_cart_study
study = create_cart_study(bpy.context.collection, name="CartStudy",
    wheel_radius=.25, body_length=1.5, body_width=.75,
    distance=2.0, frame_start=1, frame_end=96)
```

Use an explicit local collection. Only new uniquely named objects/meshes/materials/actions are created. Name conflicts are rejected, and existing artwork, camera, lights, frame range and scene settings remain unchanged.

Bounds: name ASCII opaque 1–40 characters; radius .10–.55 units; body length .8–2.6 and width .45–1.5; travel distance .3–8; frames 1–100000 and span 12–360. Axle separation is .64 times body length; two wheel diameters must not touch (2 × radius < separation), and per-frame angular travel must not exceed .35 rad. Optional flat plane creation is boolean. No existing wheel or vehicle is modified.

The four wheels have circular polygonal proxy meshes with visibly marked wheel faces, center Z = radius and fixed Y spacing. All four use positive local-Y Euler rotation so the bottom surface moves opposite the +X translation under the ideal model. Body root translates linearly; fixed axle geometry is attached rigidly to it. The finite wheel geometry approximates contact, tested against the flat plane at sampled frames. This does not prove real tire contact, no slip under force, engineering suitability, turning behavior or obstacle clearance.

Verify evaluated wheel-center height, actual nearest mesh-to-plane clearance, wheel angle changes and rigid body/axle offsets over the motion. Inspect the final shot and surrounding objects for visual intersections/framing. Use an explicit scene-specific workflow for different rolling surfaces or turning.

Run isolated tests:

```bash
blender -b -t 2 --python-exit-code 1 -P tests/test_cart.py
```
