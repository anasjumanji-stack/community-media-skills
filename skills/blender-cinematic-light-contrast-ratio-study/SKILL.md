---
name: blender-cinematic-light-contrast-ratio-study
description: Compare two tiny synthetic Blender renders as bounded fill-light power changes under a fixed key and camera, measuring relative displayed luminance in key-side and shade-side receiver patches.
---

# Blender Cinematic Light Contrast Ratio Study

Use an existing local Blender 4.x executable to examine an illustrative
key/fill contrast adjustment.

```sh
blender --background --factory-startup --disable-autoexec --python-exit-code 2 --python scripts/study.py -- --frames 49 --fill-low 20 --fill-high 90
```

A neutral diffuse floor is lit by two stationary point lights: key on
the left (fixed 160 Blender watts), fill on the right. The fill starts
low and smoothly increases toward the higher setting while light and
camera positions, key energy, colors and lens remain fixed. This is
an intentionally simple receiver geometry; the shade-side patch is
a less key-illuminated region rather than a hard cast shadow.
Actual fill energy is sampled every integer frame and compared with
the prescribed smoothstep curve.

The first and last frames are rendered at 96×64 with Cycles CPU, eight
samples and two threads. A left/key-side and right/shade-side receiver
patch are sampled from each temporary PNG. The script computes an
estimated display RGB luma ratio (left / right) and verifies that
the ratio fell as fill increased. Report prefix:
`LIGHT_CONTRAST_REPORT=`. Temporary images are removed automatically.

This ratio refers only to the two encoded-image patches and actual
synthetic scene. It is **not** a photometrically calibrated incident-light
or exposure-stop ratio, a universal cinematic recommendation, proof of
better aesthetics, or validation of a final video's image quality.
Inspect actual rendering, tone mapping, exposure, material contrast and
subject visibility to select appropriate lighting.

Bounds: 25–121 frames at 24fps; fill-low 10–35 Blender watts, fill-high
70–120 Blender watts. Fresh background factory-startup and disable-autoexec
required, existing projects refused. No project save, outside assets,
network access, package installs or paid tools.
