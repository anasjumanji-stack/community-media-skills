---
name: blender-light-sweep-study
description: Build a fresh synthetic Blender floor and keyframed moving point light, then render two tiny fixed-camera frames to measure whether the illuminated region shifts across the surface.
---

# Blender Light Sweep Study

Use an existing local Blender 4.x installation for a small lighting
motion test.

```sh
blender --background --factory-startup --disable-autoexec --python-exit-code 2 --python scripts/study.py -- --power 150 --frames 49
```

A gray diffuse plane, dark world and fixed top-down orthographic camera
form the synthetic scene. A point light is keyframed from X=-2 to X=+2
at Z=1.5 with eased progress. The script checks evaluated light position and
unchanged camera transforms at sampled integer frames, then renders first
and last frames at 96×64 with Cycles CPU, eight samples and two threads.
Actual left/right center-region luminance estimates are measured from
temporary PNGs; the expected left-to-right dominance reversal is checked.

This is real tiny synthetic render evidence, but not proof of final scene
lighting quality, animation smoothness between rendered endpoints, physically
calibrated illumination, correct production color, or collision handling.
Inspect actual renders across the full animation before incorporating a
similar lighting motion into an authorized project. The report prefix is
`LIGHT_SWEEP_REPORT=`. Temporary PNGs are removed automatically; no
existing project or final deliverable is saved.

Bounds: light power 80–300 watts as Blender node setting, 25–121 frames,
fixed 24fps, resolution and sample settings. Fresh background factory-startup
and disable-autoexec required, loaded projects refused. No outside assets,
network, package installation or paid resources.
