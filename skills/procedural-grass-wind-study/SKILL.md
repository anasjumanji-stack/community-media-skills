---
name: procedural-grass-wind-study
description: Author deterministic original Blender grass blades and an internal wind deformation animation from procedural geometry. Use for local stylized landscaping and scene motion studies without downloaded models or textures.
---

# Procedural grass wind study

Build a new independent patch of small grass blades with tapered mesh strips and animated internal deformation. Use original modeling for surrounding terrain, shrubs, roots, and detailed foreground plants. This helper does not simulate fluid dynamics, collision, or botanical growth, and is not a replacement for scene-specific art direction.

## Use inside Blender Python

Import `scripts/grass_wind.py` from the local skill folder. Pass an explicit authorized local collection; the module creates a new object, mesh, shape keys and material only. It does not alter existing objects, scene frame range, render settings, lights, or camera; it rejects conflicting object or mesh names. Preview a separate study before adding it to existing artwork.

```python
import sys
sys.path.insert(0, "/path/to/procedural-grass-wind-study/scripts")
from grass_wind import create_grass_patch
patch = create_grass_patch(bpy.context.collection, name="MeadowPatch", seed=12,
                           count=120, width=3.0, depth=1.8, height=0.35,
                           wind_strength=0.22, cycles=1.4,
                           frame_start=1, frame_end=96, key_step=3)
```

Options: count 1–1600, seed 0–65535, width/depth 0.15–100 Blender units, height 0.03–3 units, wind strength 0–0.55 (relative to each blade's height), cycles 0.1–8 across the animation interval, frame start/end 1–100000 with a maximum span of 600 frames and key step 1–20. Optional wind angle is in degrees from -360 to 360. Name is a new ASCII identifier of 1–48 characters. The object is created at local origin; transform the new patch as needed. The caller chooses scene timing and ensures the patch fits the composition.

The root of each blade stays fixed. Blade taper, height, leaning, azimuth and local wind phase vary reproducibly with the seed. Two signed shape keys form a traveling breeze; weighting grows toward the tips. Keyframes interpolate linearly between sampled sinusoidal weights, so smaller key steps give smoother curves at high frequency. To avoid obviously undersampled motion, the function requires at least four key intervals per cycle and four frames per cycle. The geometry is inexpensive and intended for stylized animation, not photoreal close-up macro detail. Use actual scene depth, lighting, enough background variation, and a low wind amplitude appropriate to the story.

Check actual deformation at different frames while keeping object transform and camera fixed. A moving camera alone does not demonstrate wind. Review silhouette, clipping, object collisions, visible subject action, and texture scale in the final shot. Do not infer finished cinematic quality from the synthetic study.

Run isolated tests using a fresh background Blender invocation:

```bash
blender -b -t 2 --python-exit-code 1 -P tests/test_grass.py
```

Set `GRASS_TEST_RENDER_DIR` to an existing empty local directory to optionally render two small synthetic PNGs at different animation frames with the same camera and lights. The test refuses to overwrite existing output, never saves a project and performs no downloads or external actions.
