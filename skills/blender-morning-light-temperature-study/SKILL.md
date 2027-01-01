---
name: blender-morning-light-temperature-study
description: Create a fresh synthetic Blender fixed-position light with an authored warm-to-cool RGB transition, and verify evaluated light colors plus two tiny endpoint render color measurements.
---

# Blender Morning Light Temperature Study

Use an existing local Blender 4.x installation to rehearse an illustrative
warm-to-cool lighting transition.

```sh
blender --background --factory-startup --disable-autoexec --python-exit-code 2 --python scripts/study.py -- --frames 49 --power 140
```

A stationary point light starts with warm RGB (1,0.52,0.22) and ends with
cool RGB (0.68,0.83,1), using hand-authored cubic smoothstep interpolation.
The light position, energy and camera are fixed. The colors are physically
motivated visual proxies for warm/cool illumination, **not** a blackbody
spectrum, measured Kelvin temperature, color-calibrated sun trajectory,
or a model of actual atmospheric scattering. No numeric color temperature
is inferred from these RGB values.

The script evaluates actual Blender light color and fixed transforms at
every integer frame. It renders two tiny synthetic gray floor images
at first and last frames (96×64, Cycles CPU eight samples, two threads)
and reports measured RGB patch means and red-minus-blue changes.
Report prefix: `MORNING_LIGHT_REPORT=`. Temporary PNGs are read locally
then removed. A passing report means the synthetic illumination color
shift was observed, not that actual final footage has natural morning
light, appropriate exposure or improved aesthetics. Review full renders,
view transform, scene materials and intentional visual context.

Bounds: 25–121 frames at fixed 24fps, Blender power setting 80–220 watts.
Fresh background factory-startup and disable-autoexec required, no loaded
project. No final render deliverable or project save; no outside assets,
network, packages or paid resources.
