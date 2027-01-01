---
name: blender-compositor-grade-study
description: Run a tiny fresh Blender synthetic-swatch render and compare explicit compositor exposure, contrast and saturation settings against an ungraded control without touching an existing project.
---

# Blender Compositor Grade Study

Use an existing local Blender 4.x executable to test a color-grade setting
against a known synthetic control. The script creates a fresh in-memory
scene with four colored emission swatches and actually renders the same
scene before and after applying compositor nodes.

```sh
blender --background --factory-startup --disable-autoexec --python-exit-code 2 --python scripts/study.py -- --exposure 0.5 --contrast 10 --saturation 0.75
```

The baseline has no compositor grade. The candidate uses Render Layers →
Exposure (stops) → Brightness/Contrast (Brightness zero) → Hue/Saturation
(Hue neutral, Value one, Fac one) → Composite. Values are bounded to
exposure -2..2 stops, contrast -30..30 Blender node units, saturation 0..2.
They are node settings, not calibrated display contrast measurements.
To check a neutral grade use 0, 0, 1.

Both renders use the same 96×64 synthetic scene, Cycles CPU four samples
and two fixed threads, Standard view transform, and PNG display output.
The temporary PNGs are read from a fresh local temporary directory and
removed automatically. No project or final image is saved.

The report prefix is `COMPOSITOR_GRADE_REPORT=`. It contains actual mean
display-encoded RGB samples from the center of each swatch, per-swatch
luminance estimates and chroma ranges, their differences, and read-back
compositor settings. The RGB sample values are not calibrated photometric
measurements; clipping and saturation estimates only apply to these swatches.
A nonzero difference means the synthetic output changed, not that its
aesthetics improved or that a different scene is color-safe.

Review actual final renders for highlight clipping, shadow/detail,
readability, skin tones if applicable, intentional visual style, and
consistent colors on target displays. No real media, outside assets, project
loads, project writes, package installs, networking or paid resource use.
The script refuses nonbackground, missing factory-startup/disable-autoexec
or loaded-file sessions. Use existing trusted Blender only.
