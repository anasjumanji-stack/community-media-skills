---
name: blender-object-handoff-study
description: Build a fresh Blender primitive handoff animation study with real object position keyframes and verify midpoint contact and sampled bounding-box separation before adapting it to an original scene.
---

# Blender Object Handoff Study

Use an existing local Blender 4.x installation to rehearse a simple prop handoff
with three in-memory primitive cubes: giver proxy, receiving proxy and parcel.
There are no people, characters or outside assets. It does not load, render,
save or change an existing project.

```sh
blender --background --factory-startup --disable-autoexec --python-exit-code 2 --python scripts/study.py -- --frames 49 --fps 24 --travel 3
```

Run in a trusted environment with an existing Blender executable. The study
moves a parcel along X from -travel/2 to +travel/2, with easing to a stop at
the midpoint before moving again. The giver touches its left face until
midpoint; the receiver approaches the opposite face and meets the parcel
at midpoint, then tracks it while the giver retreats. Both touch at the
handoff frame. Position keyframes are baked per integer frame from a cubic
smoothstep schedule, with linear in-between interpolation.

The proxy cubes are axis-aligned, unrotated and share Y/Z. Their center
separation and half-extents define an exact face-gap for this geometry.
The script evaluates every integer frame via Blender's scene.frame_set,
checks the baked locations, minimum face gaps, carrying contact before/after
handoff, midpoint double contact, initial receiver clearance and final giver
clearance. This is a bounded geometric proxy check, **not** a general
collision engine or proof of realistic contact, grip, dynamics, hand
anatomy or visually convincing exchange. Inspect intermediate frames
and collisions after adapting any real scene. The easing schedule pauses
briefly at midpoint; adjust for your narrative and actual character rig.

Look for `HANDOFF_STUDY_REPORT=` JSON in Blender stdout. A passing report
means the synthetic keyframes and sampled proxy checks passed, not that a
video was produced. Reuse the scheduling idea in authorized project code
only after reviewing its geometry, rig constraints and intended motion.

Bounds: odd frame count 25–241, FPS 12–60, travel 0.5–10 world units;
fixed parcel/proxy half widths 0.25/0.20 units. No save path, no rendering,
no external commands from script, network, packages or paid resources.
Tests include actual Blender smoke execution when installed.
