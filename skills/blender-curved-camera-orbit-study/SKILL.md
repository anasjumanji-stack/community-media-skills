---
name: blender-curved-camera-orbit-study
description: Author a new Blender camera on a smooth bounded spherical orbit around a declared look target, with measured fixed radius. Use for original local camera blocking and reveal studies, distinct from dolly or straight-line camera moves.
---

# Blender curved camera orbit study

Use the helper to create a fresh animated camera that follows a curved orbit around a declared fixed or smoothly translated target point while maintaining the specified radius at sampled frames. This is a camera blocking tool, not subject tracking, collision avoidance, scene understanding, a camera dolly, or proof that the final subject is well framed.

Import `scripts/orbit.py` in Blender Python. Supply an explicit local collection. The helper creates a new named camera and its own action only, refuses name conflicts, and does **not** assign the new camera to the scene or alter the existing camera, objects, frame range, FPS or settings. Inspect the result and choose the new camera for rendering only if authorized.

```python
from orbit import create_orbit_study
study = create_orbit_study(bpy.context.collection, name="OrbitStudy",
    radius=4.5, target_start=(0,0,1.2), target_end=(.3,0,1.2),
    start_angle=-70, arc_degrees=65, elevation=15,
    frame_start=1, frame_end=96, lens_mm=46)
```

Add the local scripts folder to the import path first. Name is an opaque new ASCII identifier, 1–40 characters. Radius .2–100 units; start angle -360..360 degrees; signed angular arc -360..360 with magnitude at least 5 degrees; elevation -75..75 degrees (avoids pole singularities); lens 20–100 mm; begin/end frames 1–100000 and span 12–360. Start and end target coordinates are explicit 3-tuples or lists, each coordinate finite and in [-1000,1000]; omit target end for a fixed target. The maximum mean angular step is 8 degrees per frame to avoid under-sampled arcs.

A smoothstep parameter interpolates the orbit angle and target. Camera position = target + radius times a spherical direction, using a constant elevation. The camera quaternion points local -Z at the declared target and uses local Y as up; signs are made continuous before sampled keyframes. Sampled linear motion between integer frames may deviate slightly from the exact sphere; verify subframes if needed. The camera does not fly through a scene-specific obstacle-aware path. It never moves an existing subject or changes its visibility.

Use returned camera and target metadata to verify evaluated radius and look direction at frame samples. Review clipping, safe composition and actual object-relative position before rendering. A correct orbit does not imply realistic action inside a stationary scene or cinematic quality.

Run isolated synthetic tests in a fresh Blender process:

```bash
blender -b -t 2 --python-exit-code 1 -P tests/test_orbit.py
```
