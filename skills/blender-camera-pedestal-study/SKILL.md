---
name: blender-camera-pedestal-study
description: Build a fresh synthetic Blender vertical camera pedestal move with fixed horizontal pose and focal length, measuring subject framing and a higher elevation marker entering frame.
---

# Blender Camera Pedestal Study

Use an existing local Blender 4.x executable for a geometric camera
elevation reveal rehearsal.

```sh
blender --background --factory-startup --disable-autoexec --python-exit-code 2 --python scripts/study.py -- --frames 49 --fps 24 --rise 1.2
```

A fixed-direction perspective camera travels vertically up with cubic
smoothstep keys, while horizontal location, orientation and lens stay
constant. It looks horizontally toward two stationary synthetic cubes:
a primary subject and a higher marker initially above the frame, becoming
visible toward the end. No dolly toward the subject, orbit or tracking
rotation is used. The marker elevation is selected from the requested
rise and camera projection to demonstrate the reveal.

The script evaluates camera and marker transforms every integer frame
and uses Blender's world-to-camera projection for all eight corners
of each cube. It checks actual vertical displacement, fixed horizontal
pose/rotation/lens, primary subject bounds inside the image, and higher
marker fully outside initially and fully inside at the end. Report
prefix: `CAMERA_PEDESTAL_REPORT=`. This verifies projected geometry only,
not rendered visibility, actual occlusion, focus, collisions, motion
smoothness across edits or aesthetic quality. Watch the real rendered
scene and choose rise, framing and reveal appropriate to the story.

Bounds: rise 0.7–1.5 world units, 25–121 frames, FPS 12–60.
Fresh background factory-startup and disable-autoexec required; loaded
projects refused. No render, project save, outside assets, network,
package installs or paid resources.
