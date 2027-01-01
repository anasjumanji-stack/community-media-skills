---
name: blender-pendulum-motion-study
description: Build a fresh synthetic Blender pivot, rod and bob with keyframed small-angle illustrative pendulum timing, then verify evaluated angular motion and fixed pivot-to-bob distance.
---

# Blender Pendulum Motion Study

Use an existing local Blender 4.x executable to test a simple swinging
prop in a new synthetic scene.

```sh
blender --background --factory-startup --disable-autoexec --python-exit-code 2 --python scripts/study.py -- --length 1 --angle-deg 12 --fps 24 --cycles 1
```

The scene contains an empty pivot, a slender rectangular rod and a small
octahedral bob, both parented to the pivot. The pivot's Y Euler angle uses
a cosine profile. The illustrative period is the small-angle ideal
pendulum approximation (T = 2π√(L/g)), with g fixed at 9.81 m/s² and
caller scene units treated as meters. Period intervals are rounded to
the nearest integer frame; the report shows both calculated and effective
periods. Angle amplitude is limited to 1–20 degrees. This is prescribed
kinematic animation, not a physical simulation: at larger angles, with
damping, driven motion, mass distribution, flexible rods, collisions or
other conditions, this formula does not describe realistic behavior.
Do not use it for engineering or safety validation.

Actual Blender position/rotation keyframes are inserted per frame. The
script evaluates transforms on all integer frames, reconstructs bob swing
angle from world position, checks angle agreement, pivot-to-bob distance,
rod midpoint and endpoint alignment and cycle closure. The report uses
`PENDULUM_STUDY_REPORT=`. Intermediate linear angle interpolation preserves
rigid parenting but is not continuous physical dynamics. Review all
artistic timing, collisions, legibility and actual rendered movement before
using a similar rig in an authorized production.

Limits: length 0.25–3 world units, amplitude 1–20°, FPS 12–60, cycles 1–3,
bounded to at most 650 evaluated frames. Existing project loads, save paths,
rendering, external assets, network, installs or paid tools are not allowed.
The script refuses loaded project/nonbackground sessions or absent
factory-startup and disable-autoexec switches. It creates only an in-memory
synthetic scene and exits; test results are not proof of final film quality.
