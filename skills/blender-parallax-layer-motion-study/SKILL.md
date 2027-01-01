---
name: blender-parallax-layer-motion-study
description: Build a fresh synthetic Blender three-layer scene with independent keyed translation at distinct depths and measure relative projected displacement from a fixed perspective camera.
---

# Blender Parallax Layer Motion Study

Use an existing local Blender 4.x executable for a geometric depth-motion
rehearsal.

```sh
blender --background --factory-startup --disable-autoexec --python-exit-code 2 --python scripts/study.py -- --frames 49 --fps 24 --travel-scale 1
```

Three small synthetic planes occupy depths 4, 7 and 10 relative to a fixed
perspective camera. Each plane has its own X-translation keys, starting
at different X/Z positions. Their base travel distances are 1.2, 0.9, and
0.6 world units multiplied by the requested travel scale. Progress is
smoothstep, with linear interpolation between per-frame keys. The camera
and focal length remain stationary; the depth-dependent relative
image-plane movement is not a camera-only zoom.

The script evaluates world transforms and Blender's perspective projection
of each plane center on every integer frame. It verifies each actual layer
moved, constant depth, distinct world travel, projected near-to-far
displacement order, and fixed camera position/rotation/lens. The report
prefix is `PARALLAX_STUDY_REPORT=`. Projected displacement is in normalized
camera coordinates, with 1 equal to full image width, and not actual
measured rendered pixel motion.

This is a geometric demonstration, not a rendered video or proof of
visibility, occlusion, scene depth quality, material motion, collision or
originality. Inspect actual renders and intended foreground/midground/
background motion before adapting a production scene.

Bounds: frames 25–121, FPS 12–60, travel scale 0.5–1.5. Fresh background
factory-startup and disable-autoexec enforced, no loaded project, render,
save, outside assets, network, installation or paid resources.
