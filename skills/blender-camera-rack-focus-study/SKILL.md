---
name: blender-camera-rack-focus-study
description: Construct a fresh synthetic Blender camera with an animated focus-distance shift between two stationary depth markers, verifying evaluated focus targets while the camera and lens remain fixed.
---

# Blender Camera Rack Focus Study

Use an existing local Blender 4.x executable to rehearse a focus shift
without moving or zooming the camera.

```sh
blender --background --factory-startup --disable-autoexec --python-exit-code 2 --python scripts/study.py -- --near 3 --far 7 --frames 49 --fps 24 --fstop 2.8
```

A fixed perspective camera faces +Y toward two small synthetic marked
cubes at different optical-axis depths and different horizontal
positions. The camera's depth of field is enabled. Lens and f-stop stay
fixed while the **focus distance is actually keyframed** from the nearer
optical depth to the farther one using smoothstep timing and linear
interpolation between per-frame keys. Unlike a constant focus setting,
the focal plane moves through the scene. Optical-axis depth is used,
not Euclidean distance to an off-axis object center.

The script samples Blender's evaluated Camera.dof.focus_distance and both
target world transforms at each integer frame, checks first and last focus
distance against the corresponding marker's actual camera-space depth,
monotonic shift, target stability, and unchanged camera transform, lens
and aperture. It also checks the evaluated focus values against the
declared curve. The report prefix is `RACK_FOCUS_REPORT=`.

A passing report verifies a synthetic camera setting animation, not
actual depth-of-field blur, focus sharpness, lens breathing, optical
realism, motion visibility or artistic quality. This is source-only:
no images are rendered. Review actual blur with the chosen renderer,
sensor/aperture, focal length, target geometry, clipping planes and
full-size renders before adapting an authorized production project.

Bounds: near 1–5 world units, far 2–12 units and at least 0.5 beyond near,
frames 25–121, FPS 12–60, f-stop 1–16. Fresh background factory-startup
and disable-autoexec required; existing loaded project refused. No
rendering, saving, outside assets, network, package installs or paid tools.
