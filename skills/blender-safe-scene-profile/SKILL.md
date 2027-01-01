---
name: blender-safe-scene-profile
description: Create a fresh synthetic Blender scene in an isolated background session and verify explicit render settings by reading them back, without loading or modifying an existing project.
---

# Blender Safe Scene Settings

Use an existing local Blender 4.x executable. This helper configures a fresh
in-memory scene and synthetic cube, reads settings back, and exits. It does
not render, save a project, or touch an existing scene on disk.

```sh
blender --background --factory-startup --disable-autoexec --python-exit-code 2 --python scripts/check_profile.py -- --width 720 --height 1280 --fps 24 --samples 32 --threads 4 --view-transform AgX
```

Run in a trusted local environment, with the script path pointing at this
skill. Always use factory startup and disable autoexec. Do not supply a
project file or an untrusted Blender executable. The script accepts a bounded
set of numeric settings and a Standard or AgX color view transform. It uses
Cycles with explicit CPU rendering, fixed thread count and samples, 100%
resolution, square pixels, integer FPS, neutral exposure and gamma, and PNG
output format. It does not select a camera, light, material, or actual output
file. Aspect ratio is calculated from the read-back width and height.

The JSON report is prefixed by `SCENE_SETTINGS_REPORT=` because Blender may
also print its own process messages. A passing report means the settings
matched readback in this fresh scene, not that a real project is configured,
that the image quality or render speed is sufficient, or that rendering
succeeded. Some versions may not support the requested color transform;
the script fails visibly rather than choosing another one.

Bounds: width and height 64–4096, FPS 1–120, samples 1–512, CPU threads 1–64.
No project save, file overwrite, renderer launch, network, paid resources or
package installation. Actual project integration is a separate authorized
change. Run the supplied smoke tests with an installed Blender executable;
they skip only if Blender is unavailable.
