---
name: procedural-water-ripple-study
description: Create and verify an original bounded Blender mesh-ripple study with moving radial displacement, fixed shore, deterministic animation and optional two tiny synthetic preview renders. Use when prototyping visible internal water motion, without importing external artwork or altering an existing project.
---

# Procedural water ripple study

Use this helper to create an independent stylized test pond in a **fresh background Blender factory-startup session**. The surface is real mesh geometry with animated shape keys: a damped radial wave packet advances from an explicit source, while the rim remains at its original elevation. Stationary bank, camera, floor and lights provide visual references. The helper is a kinematic animation demonstration, not a physical fluid simulation, scientific prediction, or substitute for visual review.

A blank synthetic-study authorization is required. Existing project paths, preexisting named study scenes, out-of-range parameters and oversized meshes are refused. Nothing is saved or rendered by default. No internet, downloads, image files, external materials or plugins are used. A material is created only within the new scene.

## Run a local fresh scene

Blender 4.x (bundled Python only):

```sh
blender --background --factory-startup --threads 2 --python-exit-code 2 \
  --python scripts/ripple_study.py -- --create-blank-study \
  --radius 1.5 --rings 22 --segments 56 --frames 25 --fps 12 \
  --amplitude 0.075 --wavelength 0.4 --speed 0.72 --decay 0.65 --width 0.32
```

For optional two 128×128 PNGs, additionally supply `--render-demo --output-dir NEW_DIRECTORY`. The directory must not exist, both fixed output filenames are written only there, and all rendering uses CPU Cycles, eight samples and two fixed threads. The tool does not save any Blender file or modify an existing project.

Parameters are bounded: radius 0.8–3 world units, radial rings 12–32, angular segments 24–64, frames 8–36, fps 8–24, displacement amplitude 0.015–0.15, wavelength 0.2–1.0, propagation 0.25–1.8 world units/sec, decay 0.15–2.5/sec, envelope width 0.18–0.6. Source is a pair of coordinates within the inner half-radius (default center). The wavelength and mesh density must also satisfy minimum radial/angular sampling checks. Unlike fluid settings, these are animation controls and do not imply measured physical parameters.

### Inspect and verify
- Confirm the stationary camera, bank and world remain fixed; sample the evaluated pond mesh at early and later integer frames. At least some internal vertex elevations must change; the outer ring must remain at zero.
- Validate that the baked shape keys match the deterministic numerical reference. Mesh animation, not just camera movement, is necessary but doesn't guarantee polished water.
- Compare the optional two PNGs to see moving surface reflections. Refine lighting and surface detail on an authorized separate study; do not apply to original artworks automatically.
- Run `python -m unittest discover -s tests -p 'test_math.py'` for pure math/validation tests and `blender --background --factory-startup --threads 2 --python-exit-code 2 --python tests/test_blender.py` for actual evaluated-geometry and isolation tests.

Use original source and inspect any output before production use. No automatic publication or rights claim.

Optional actual-export smoke test: `blender --background --factory-startup --threads 2 --python-exit-code 2 --python tests/test_render.py`. It writes only two temporary synthetic PNGs and verifies that rendered pixels differ, in addition to the direct evaluated-coordinate checks. The temporary directory is removed by that test; user project data is never used.
