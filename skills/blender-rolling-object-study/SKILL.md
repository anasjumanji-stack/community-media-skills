---
name: blender-rolling-object-study
description: Create an original Blender sphere rolling along a flat plane with coordinated radius-distance angular motion and linear translation. Use for local prop animation and contact timing studies without physics baking or downloaded assets.
---

# Blender rolling object study

Create a new marked synthetic sphere, translation pivot, roll-axis pivot, and optional flat plane. Rotation and distance obey the ideal rolling relation angle = distance / radius in radians. This is **deterministic kinematic blocking**, not a rigid-body solver, friction or collision simulator. It is intended for original local animation studies, not a claim about actual object behavior on uneven surfaces.

## Create a new study

Import `scripts/rolling_object.py` in Blender Python. Supply an explicit authorized local collection. The helper creates only uniquely named new objects, materials, meshes and actions; conflicting names are rejected. It does not change existing art, the scene's FPS/range, camera, lighting or render settings.

```python
import sys
sys.path.insert(0, "/path/to/blender-rolling-object-study/scripts")
from rolling_object import create_rolling_study
study = create_rolling_study(
    bpy.context.collection, name="RollingStudy",
    radius=.35, distance=2.0, speed=.6, fps=24,
    frame_start=1, direction=0, create_plane=True
)
```

Options: opaque ASCII name 1–40 characters; radius .05–2 Blender units; distance .1–10 units; requested speed .05–5 units/sec; integer FPS 12–60; integer start frame 1–100000; direction in degrees -360..360 (0 moves +X). The derived interval must span 2–1200 frames and fit within frame 100000. Optional `create_plane` must be boolean.

The root starts at `(0,0,radius)`; translation follows a straight path over Z=0. A static axis pivot turns local Y to the rolling direction's perpendicular horizontal axis. The marked child sphere rotates around local Y with positive angle = traveled distance/radius, so its bottom surface has opposite instantaneous tangential velocity to root translation under the ideal model. Angle uses linear Euler keys rather than quaternion shortest-path interpolation (which could lose full turns). The duration is rounded up to whole frame intervals; actual speed is reported and can be slightly lower than requested. Set the intended playback FPS yourself; the tool does not change the scene. A plane, when enabled, spans the complete path with end margins.

The sphere is a finite polygonal proxy with a nominal radius, smooth shading and original colored patches to show turning. The mathematical center-to-plane clearance is radius; polygon facets approximate the surface. It does not prevent object intersections, model slipping, deformation, acceleration, rolling resistance or speed changes. For a nonflat surface or changing speed, build and check the scene-specific contact path separately.

Inspect actual evaluated center position, angle and mesh clearance across frames. Keep the camera static when proving internal rolling movement. Verify visible contact and material marks in the finished shot, not just the path math. No existing prop is altered by the study.

Run synthetic tests in a fresh background Blender process:

```bash
blender -b -t 2 --python-exit-code 1 -P tests/test_rolling.py
```

Set `ROLL_TEST_RENDER_DIR` to an existing empty local directory to optionally render two tiny fixed-camera synthetic PNGs. The test refuses overwrite, never saves a project, and performs no downloads or external actions.
