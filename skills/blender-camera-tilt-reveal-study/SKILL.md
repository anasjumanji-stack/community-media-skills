---
name: blender-camera-tilt-reveal-study
description: Build a fresh synthetic Blender fixed-location camera tilt with keyed pitch from a low to a high vertical marker and verify evaluated projected reveal without translation or yaw.
---

# Blender Camera Tilt Reveal Study

Use an existing local Blender 4.x executable to rehearse a vertical
camera rotation, distinct from a pedestal translation or horizontal pan.

```sh
blender --background --factory-startup --disable-autoexec --python-exit-code 2 --python scripts/study.py -- --tilt-deg 35 --frames 49 --fps 24
```

A level portrait perspective camera at the world origin initially looks
along +Y. It smoothly tilts upward around X while camera location,
lens, yaw and roll remain fixed. Two stationary cubes share the same
vertical plane at Y=4: a low marker initially centered and a high
marker above the original frame. The high marker elevation is chosen
from the requested tilt angle so it finishes on the optical axis.
Pitch follows a cubic smoothstep with per-frame keyframes and linear
between-key interpolation.

The script uses evaluated Blender transforms and actual perspective
projection of all eight corners of both markers at every integer frame.
It checks the intended pitch profile, fixed position and lens, unchanged
yaw/roll, stationary markers, monotonic image-plane center shifts, initial
low marker inside and high marker above frame, final high marker centered
inside and low marker below frame. Report prefix: `TILT_REVEAL_REPORT=`.

This demonstrates projected geometry, not rendered visibility,
occlusion, subject scale, collision, focus pull, motion blur, composition
or finished storytelling quality. Review the actual production render
and choose a tilt that suits the subject and sequence.

Bounds: tilt 32–48°, frames 25–121, FPS 12–60. Fresh background
factory-startup and disable-autoexec required; existing loaded project
refused. No render, project save, outside assets, networking,
package installs or paid resources.
