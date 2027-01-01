---
name: blender-lantern-light-flicker-study
description: Create a fresh synthetic warm lantern-light intensity variation with bounded slow authored modulation and measure evaluated light power and two tiny render luminance samples.
---

# Blender Lantern Light Flicker Study

Use an existing local Blender 4.x executable to test subtle warm
illumination variation in a synthetic scene.

```sh
blender --background --factory-startup --disable-autoexec --python-exit-code 2 --python scripts/study.py -- --power 120 --fraction 0.12 --frequency 0.6 --frames 73
```

A fixed warm point light and decorative lantern ring stand over a diffuse
floor, viewed by a stationary top-down camera in a dark world. The light
energy is keyed using a hand-authored combination of two smooth
sinusoids: 0.75 weight on the base frequency and 0.25 weight on twice
that frequency with phase offset. The variation is bounded to
power × (1±fraction); the camera and light transform remain fixed.
The frequency is limited to 0.3–0.8 Hz, so the highest authored component
is at most 1.6 Hz. This is a slow illustrative modulation, not a model of
real combustion, and these limits do **not** guarantee visual accessibility,
photosensitivity safety, or freedom from harmful flashing in a final edit.
Review actual full video and applicable accessibility guidance; avoid
strong, rapid or unexpected luminance changes.

Every integer frame is evaluated for actual keyed light energy,
fixed transforms and the declared bounds. The minimum and maximum
measured-energy frames are rendered at 96×64 using Cycles CPU eight
samples and two threads. A floor patch's displayed luminance estimate
is compared between those frames. Temporary PNGs are read locally and
automatically removed; no project or deliverable image is saved.
Report prefix: `LANTERN_FLICKER_REPORT=`. Passing only means this synthetic
power curve and two sample images changed as measured, not that a
production is safe, visually appealing or photometrically calibrated.

Bounds: power 80–220 Blender watts, fraction 0.05–0.2, frequency 0.3–0.8Hz,
49–121 frames at fixed 24fps. Fresh background factory-startup and
disable-autoexec required, existing loaded projects refused. No external
assets, network, install or paid resources.
