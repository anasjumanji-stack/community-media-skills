---
name: blender-depth-of-field-study
description: Build a real Blender synthetic three-depth camera focus study with explicit subject distances, focal length and aperture F-stop. Use to render near-focus and far-focus variants and compare a declared edge-strength proxy, not to assess actual footage or image quality.
---

# Blender depth-of-field study

Create three original striped planar subjects at known camera-axis depths. A fixed perspective camera uses actual Blender depth-of-field settings. It holds focal length, camera transform, aperture, subjects, and render settings constant while changing only focus distance from the near subject to the far subject. The comparison measures adjacent horizontal luminance differences within known synthetic board regions; this is an edge-strength proxy, not a general sharpness metric or a judgment of image quality.

Tested on Blender 4.3.2. Choose explicit near, middle, and far distances in world units (.6–10), strictly increasing with at least .15 units between adjacent subjects. Choose focal length (25–85 mm) and aperture F-stop (.2–16). Different apertures, depths and scene scales may produce weak or ambiguous differences; report measured results, never infer an improvement from a predetermined expectation.

Use a fresh background factory-startup session, explicitly authorizing a new synthetic scene. Never open an existing Blender file with this helper. No output is written by default.

```bash
blender --background --factory-startup --threads 2 --python-exit-code 2 --python scripts/build_dof.py -- --create-blank-test-scene --near-distance 1 --middle-distance 2.5 --far-distance 5 --lens-mm 50 --f-stop .35
```

Append --render-compare --output-dir NEW_DIRECTORY to render two 144×96 PNGs (Cycles CPU, two threads, 32 samples) and print the measured edge proxies for both focus positions. Append --save-blend --output-dir NEW_DIRECTORY to save the new project with near focus restored. Both actions can be requested together. The output directory must not exist; existing files and projects are not overwritten. The tool creates only original simple emissive subjects, without importing, modifying or assessing external artwork.

Run actual camera, optical settings, output safety, and tiny-render comparison tests:

```bash
blender --background --factory-startup --threads 2 --python-exit-code 2 --python scripts/test_dof.py
```

A larger edge proxy means more adjacent luminance variation in that synthetic region, not guaranteed aesthetic superiority. Results depend on the subject pattern, sampling noise, resolution, and optical settings; the study cannot verify focus or image quality of unrelated artwork.
