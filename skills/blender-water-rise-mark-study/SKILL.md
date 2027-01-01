---
name: blender-water-rise-mark-study
description: Build an illustrative Blender water plane and fill body rising through a fixed graduated container with verified marker crossings. Use to prototype visible liquid-level changes; not for hydrodynamics, volume calibration, or modifying existing artwork.
---

# Water-rise mark study

Create an original synthetic open-front container, evenly spaced fixed tick markers and a colored fill body with a horizontal surface plane. The plane rises monotonically, and the fill body stretches from the fixed container base to the same level. Verify actual evaluated surface vertices and crossing frames against the marker heights. This is a literal geometric level animation, not fluid simulation or a volumetric measuring device.

Tested on Blender 4.3.2. Choose 24–120 frames, container interior height .8–2.4 units, interior width .55–1.3 units, 3–8 markers, and initial/final fractional levels .05–.30 and .65–.95 of container height. Marker heights are k×height/(marker_count+1). The water remains inside the prescribed range and crosses at least one fixed marker. A crossing is the first integer frame at or above the marker within 0.000001 world-unit numerical tolerance; a marker already touched at frame one is not a new crossing.

Use a fresh background factory-startup session with explicit new-scene authorization. Do not load an existing project. No file is written by default.

```bash
blender --background --factory-startup --threads 2 --python-exit-code 2 --python scripts/build_rise.py -- --create-blank-test-scene --frames 49 --height 1.6 --width .9 --markers 5 --start-fraction .12 --end-fraction .88
```

Append --render-demo --output-dir NEW_DIRECTORY for three 96×96 fixed-camera previews (Cycles CPU, two threads, eight samples), or --save-blend --output-dir NEW_DIRECTORY for the new .blend. The directory must not exist. Run actual evaluated water-level and rendered-motion tests:

```bash
blender --background --factory-startup --threads 2 --python-exit-code 2 --python scripts/test_rise.py
```

This is an illustrative visible cross-section. No overflow, turbulence, pressure, buoyancy, refraction, calibrated volume, or physical measuring accuracy is inferred.
