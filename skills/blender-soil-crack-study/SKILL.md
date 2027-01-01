---
name: blender-soil-crack-study
description: Prototype an original bounded opening of a narrow irregular seam in two synthetic soil tiles with actual Blender mesh geometry and keyframed object separation. Use when exploring internal ground motion in a fresh local scene, without external assets or modification of existing artwork.
---

# Blender soil crack study

The helper creates two original closed soil meshes, each with the same deterministic irregular seam and a vertical inner wall. Their matched edges start together and move oppositely by a bounded amount, opening a visibly narrow gap above a stationary underlay. The fixed camera reveals the internal motion. This is an intentionally small, safe illustration using keyframed geometrical separation, not a geological simulation, physical fracture solver, hazard model, or depiction of an actual event.

Use an **explicitly authorized fresh, unloaded Blender background factory-startup process**. The helper refuses loaded projects, non-factory contexts, missing authorization, previous scene names, or out-of-bounds settings. It does not open, save, inspect or change existing artwork. Materials are generated locally; no external textures, dependencies, network or assets are required.

## Run

```sh
blender --background --factory-startup --threads 2 --python-exit-code 2 \
  --python scripts/soil_crack.py -- --create-blank-study \
  --half-width 1.05 --length 2.6 --depth 0.22 --segments 16 \
  --jitter 0.12 --gap 0.24 --frames 25 --fps 12 --seed 417
```

The numeric animation bounds are half-width 0.75–1.6, length 1.4–3.0, depth 0.12–0.35, seam segments 8–24, seam jitter 0.025–0.18, final full gap 0.05–0.32, 12–36 frames and 8–24 fps. The seed is an integer 0–65535. Values are synthetic Blender world units, not real fracture predictions.

Nothing is written by default. Add `--render-demo --output-dir NEW_DIRECTORY` for two actual 128×128 PNGs at first and last frame, CPU Cycles, eight samples, fixed two threads. Output directory must not exist; no .blend is saved. A small scene/render check is not a guarantee of production visual quality.

## Verify geometry and animation

- Seam coordinates are generated reproducibly in monotonic Y order. Each tile contains the same matching seam points at frame one, plus actual top, bottom and side faces.
- Smoothstep position samples are keyframed with linear frame interpolation. The left and right meshes move oppositely; initial gap is zero and the final measured separation equals the specified `gap`. Check actual evaluated world coordinates, not only labels or camera differences.
- The underlay, camera and lights stay fixed. A dark narrow strip should become visible as the seam opens. This does not simulate soil propagation, pressure, plate movement, or subsurface mechanisms.
- Compare the tiny start and end renders and inspect any future production asset separately.

Pure math validation: `python -m unittest discover -s tests -p 'test_math.py'`. Evaluated Blender scene test: `blender --background --factory-startup --threads 2 --python-exit-code 2 --python tests/test_blender.py`. Optional tiny actual export smoke test: `blender --background --factory-startup --threads 2 --python-exit-code 2 --python tests/test_render.py`. The latter uses two temporary synthetic PNGs only, then removes its own test directory.

Do not automatically apply this effect to an existing project or infer real events or scientific claims. No publication is performed.
