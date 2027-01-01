---
name: blender-camera-follow-target-study
description: Build a fresh synthetic Blender moving target with a translating follow camera and verify evaluated relative offset, tracking and projected target bounds margin.
---

# Blender Camera Follow Target Study

Use an existing local Blender 4.x installation to rehearse a following
camera that translates with a moving object rather than zooming or
orbiting a stationary target.

```sh
blender --background --factory-startup --disable-autoexec --python-exit-code 2 --python scripts/study.py -- --frames 49 --fps 24 --travel 2
``

A primitive cube follows a smoothstep 3D translation with modest lateral
curvature and height variation. The camera is parented to the stationary-
orientation target at fixed offset (0,-4,2), with a Track To constraint
aiming its -Z axis toward the target using Y up. The camera lens remains
fixed. Both target and camera actually translate in world space.

The script evaluates all integer frames, measures the constant world
camera-to-target offset, camera aim direction, target and camera position
readback, fixed lens, and projected eight cube corners. It checks all
corners stay within a conservative normalized frame margin and the
projected center remains centered. Report prefix:
`CAMERA_FOLLOW_REPORT=`. Bounds are measured with Blender's projection,
not actual rendered footage. This does not establish occlusion, collision,
motion blur, focus, safe visual experience, creative composition, or
production quality. Review intended actual scene, rig, camera clipping
and framing after adapting this idea.

Bounds: 25–121 frames, FPS 12–60, travel 0.5–3 world units. Fresh background
factory-startup and disable-autoexec required; existing loaded project
refused. No render, project save, outside assets, network, installation or
paid tools.
