---
name: blender-depth-fog-study
description: Create and render a tiny synthetic Blender depth study with three equal-color objects and distance-based material haze, measuring whether foreground-to-background brightness separation appears as planned.
---

# Blender Depth Fog Study

Use an existing local Blender 4.x executable to test a stylized material
haze idea in a fresh synthetic background scene. This is not a true
volumetric simulation or a final-scene quality assessment.

```sh
blender --background --factory-startup --disable-autoexec --python-exit-code 2 --python scripts/study.py -- --density 0.15
```

The script builds three front-facing planes at depths 3, 6 and 9 with
distinct horizontal positions, equal base color and an orthographic camera.
A simplified homogeneous-medium transmittance approximation,
`T = exp(-density * depth)`, determines the blend between dark object color
and light haze. This is a material color approximation only: no actual
light transport, volumetric scattering, atmospheric shadows or occlusion.
It can help design visual separation before choosing a production approach.

A clear control and hazed version are actually rendered at 96×64, four
Cycles CPU samples and two fixed threads. Center-region pixel luminance
estimates from each plane are reported for both, with far-minus-near
contrast and measured increments. The PNGs are created in a fresh temporary
directory, read locally, then removed automatically; no project or
deliverable image is saved. The script refuses nonbackground mode, missing
factory-startup/disable-autoexec switches or a loaded project.

Look for `DEPTH_FOG_REPORT=` JSON in Blender stdout. A passing report means
this tiny specific synthetic test produced the expected monotonic depth
brightness differences. It is not proof that hazing improves an actual
production, nor evidence of rendered animation, physically accurate fog,
or color consistency on a different renderer. Review actual foreground,
middle ground, background, lighting, material detail, silhouette visibility,
and full-size image before adapting. Keep readability and intentional
atmosphere in balance.

Density bound 0.05–0.4 (inverse world units); fixed small image, three planes
and render settings. Standard local Blender only, no external assets,
network, installation, paid services or existing project changes.
