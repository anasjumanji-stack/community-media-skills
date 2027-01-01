---
name: blender-animated-shadow-study
description: Create a fresh synthetic Blender scene with fixed lighting and camera and a moving opaque blocker, then measure the changing shadow position from tiny endpoint renders.
---

# Blender Animated Shadow Study

Use an existing local Blender 4.x executable to rehearse shadow
movement caused by an independently moving scene object.

```sh
blender --background --factory-startup --disable-autoexec --python-exit-code 2 --python scripts/study.py -- --frames 49
```

A gray diffuse plane, fixed angled sun and fixed top-down orthographic
camera form the synthetic scene. An opaque cube translates along X
from -1.5 to +1.5 with smoothstep keyed motion. The directional light
casts a shadow displaced along Y so a sample strip measures the floor
rather than the cube. The script samples evaluated blocker position and
fixed camera/light transforms on all integer frames, then renders the
first and last frames at 96×64 using Cycles CPU eight samples and two
threads. It measures left/right region luminance and difference-weighted
horizontal centroids in the displaced shadow strip to check the expected
shadow shift.

The report begins with `ANIMATED_SHADOW_REPORT=`. This is evidence of
actual synthetic endpoint images, not proof of calibrated physical light,
stable shadow motion at every rendered frame, production lighting quality,
or absence of collisions. The measured centroids are change regions in
the sampled strip, not global segmentation of every shadow. Inspect a
full rendered production sequence and scene geometry before adapting.

Bounds: 25–121 frames at fixed 24fps, fixed low render resolution, materials,
light and sample settings. Temporary PNGs from both endpoint renders are
read locally and removed automatically. No render deliverables or project
save, existing projects, external assets, network, installations or paid
tools. Fresh background factory-startup and disable-autoexec required.
