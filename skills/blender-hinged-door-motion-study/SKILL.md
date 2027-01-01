---
name: blender-hinged-door-motion-study
description: Create a fresh synthetic Blender hinged slab and sample its open, hold and close animation to verify a stationary hinge line and expected door geometry.
---

# Blender Hinged Door Motion Study

Use an existing local Blender 4.x executable for a synthetic prop study.
No existing file, project save or rendered footage is involved.

```sh
blender --background --factory-startup --disable-autoexec --python-exit-code 2 --python scripts/study.py -- --width 1 --height 2 --angle-deg 90 --move-frames 24 --hold-frames 12
```

A rectangular primitive slab is parented to an empty at the vertical
hinge axis. Its local edge center line lies exactly on that axis. The pivot
rotates about Z from closed to the selected angle, holds, and returns to
closed. Per-frame position-angle keys use cubic smoothstep progress and
linear between-key interpolation.

The script evaluates each integer frame in Blender, checking both ends
of the hinge center line remain at fixed world coordinates, the slab's
outer edge stays the specified distance from that axis, and reconstructed
world rotation follows the declared timing. It also checks the hold and
final closure. Read the `DOOR_STUDY_REPORT=` JSON. It is a geometric proxy
study, not proof of hinge mechanics, real contact physics, obstacle
clearance, collision-free motion, or aesthetic quality. Check the actual
door geometry and surroundings when adapting it.

Bounds: width 0.3–3, height 0.5–4 world units, opening angle 15–110°,
movement 12–90 frame intervals for each direction, hold 2–90 intervals,
fixed 24fps. Fresh background factory-startup and disable-autoexec
required, loaded files rejected. No render, save, network, outside
assets, package installs or paid resources.
