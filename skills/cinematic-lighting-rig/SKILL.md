---
name: cinematic-lighting-rig
description: Author an original physically lit three-point area-light rig in a fresh synthetic Blender scene with explicit key, fill, rim locations and powers. Use for a blank-scene lighting prototype or a controlled tiny render comparison; not for automatically relighting or modifying existing artwork or projects.
---

# Cinematic lighting rig

Use this helper with Blender 4.x to create a reusable three-point area-light prototype on a new, explicitly authorized synthetic scene. The rig uses three area lights with independently specified positions, powers in watts, and sizes in Blender world units, aimed toward the same target. This is a demonstration, not a promise of cinematic quality.

1. Obtain the intended target position, each light's location, wattage and size. The following values are a starting point for a small synthetic subject only. Appearance depends on geometry, exposure, materials, scale and render engine.
2. Launch Blender in a fresh, background factory-startup session (never open an existing project with this script). Explicitly authorize the new synthetic scene. The script refuses loaded project files or a scene name collision, creates a new scene without changing the original startup scene, and defaults to no world background.
3. Specify an optional world only if wanted: pass --world-rgb R G B (linear RGB, each 0–1) together with --world-strength N. Without both, omit them; the new scene has no world. Nothing is written by default.

Example (no saved file, no render):

```bash
blender --background --factory-startup --threads 2 --python-exit-code 2 --python scripts/create_rig.py -- --create-blank-test-scene --target 0 0 1 --key-position -3 -4 5 --key-power 650 --key-size 3 --fill-position 4 -2 3 --fill-power 180 --fill-size 4 --rim-position 1 4 4 --rim-power 400 --rim-size 2
```

To save an actual .blend, also provide --save-blend --output-dir NEW_DIRECTORY. To generate a tiny original demonstration cube/sphere/floor with two render variants, also use --render-demo (requires --output-dir). The directory must not exist; the script creates it once and uses fixed output filenames. The demo draws a key-only image and a full-rig image using Cycles CPU, 2 threads, 96×96 pixels, 8 samples; it is not a measurement of aesthetic quality. Saving writes the full rig with demo objects if the demo was requested. Existing projects and output files are never intentionally overwritten.

See scripts/create_rig.py for the CLI and reusable create_rig function. Inspect the test renders and adjust lighting on a separate authorized copy of the intended artwork if later requested; this tool does not import, relight, or inspect external artwork. Run scripts/test_rig.py in an independent factory-startup session for deterministic structural tests. Blender and its bundled Python suffice; no add-ons, network access, or extra packages.
