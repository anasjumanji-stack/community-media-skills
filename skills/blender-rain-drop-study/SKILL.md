---
name: blender-rain-drop-study
description: Prototype original falling rain droplets, timed receiving-surface contact, expanding impact rings and short splash arcs with actual Blender object keyframes. Use to verify bounded internal motion in a fresh synthetic scene without downloaded materials or changes to existing artwork.
---

# Blender rain drop study

This helper makes a deterministic original rain study on a stationary shallow receiving surface. Falling ellipsoids contact the surface, disappear without passing through it, and produce timed expanding rings and short splash bead arcs. The camera and receiving surface are stationary. It is a visually motivated kinematic animation; it does not solve fluid dynamics, measure impact forces, or substantiate scientific claims.

The helper refuses loaded projects, non-factory-startup or non-background sessions, missing explicit synthetic-study authorization, and duplicate named study scenes. Original projects are not opened, saved, inspected or changed. No external assets, internet, plugins or additional packages are used.

## Run

```sh
blender --background --factory-startup --threads 2 --python-exit-code 2 \
  --python scripts/rain_study.py -- --create-blank-study \
  --frames 35 --fps 12 --ripple-life 9 \
  --drop -0.58 -0.30 1.70 12 0.047 \
  --drop 0.51 -0.52 1.45 16 0.052
```

Each repeatable `--drop` is X, Y, initial bottom clearance, integer impact frame, nominal radius; if omitted four synthetic entries are provided. Bounds: 1–12 drops, planar coordinates −0.85..0.85 world units, clearance 0.70..2.2, radius 0.025..0.085, impact frame 5..24 and early enough for the entire ripple interval. Total frames 12–36; fps 8–24; ripple interval 5–12 frames. Duplicate impact position/time and invalid finite values are refused. Do not treat these units as verified natural droplet sizes or elapsed meteorological times.

By default nothing is written. To render two tiny CPU Cycles previews (128×128, eight samples, fixed two threads), append `--render-demo --output-dir NEW_DIRECTORY`. The destination must not exist; only two PNGs are written. No Blender file is saved.

## Verify

- The drop's bottom clearance follows a deterministic nonnegative keyframed trajectory. At its contact frame the drop reaches the surface; after contact visibility switches off and it remains at/above ground. Linear keyframes interpolate physical positions/scales; discrete render visibility uses constant keys.
- The ring is invisible before contact, expands during the bounded impact interval and becomes invisible after that interval. Four original splash beads per impact remain above the surface through their brief arcs. Verify evaluated transforms, ground clearance and contact timing, not just output labels.
- The camera, illumination and receiving surface are unanimated; any observed droplet/ring/splash motion comes from actual object transforms.
- Compare the optional early and impact-phase PNGs. Distinct frames are not by themselves proof of polished rain or fluid realism.

Run pure validation tests: `python -m unittest discover -s tests -p 'test_math.py'`. Run actual evaluated-object tests: `blender --background --factory-startup --threads 2 --python-exit-code 2 --python tests/test_blender.py`. Run tiny actual-export test: `blender --background --factory-startup --threads 2 --python-exit-code 2 --python tests/test_render.py`. It uses only temporary synthetic PNGs and clears its own test files.

Do not automatically import the study into existing artwork, infer production quality, or publish any output.
