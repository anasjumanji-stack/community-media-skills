---
name: blender-camera-dolly-builder
description: Build an actual keyframed Blender camera dolly that smoothly travels between explicitly declared positions while tracking a fixed target in a new synthetic scene. Use for a blank-scene camera-motion prototype, not for editing existing project cameras or guaranteeing visual quality.
---

# Blender camera dolly builder

Create an original Blender perspective-camera dolly (tested on Blender 4.3.2; other versions may use a different animation API) between two world-space positions. Its location follows a straight line with smooth cubic ease-in/ease-out, and a Track To constraint continuously aims the optical axis at an explicit fixed target. It moves the camera, not the subject, and does not animate focal length.

1. Choose starting and ending camera positions, a fixed look-at target, focal length in millimeters, and start/end frame numbers. All positions must be finite and different camera endpoints; do not put the target on the camera path. The tool rejects a camera path running within 0.01 world units of the target.
2. Use a fresh background factory-startup Blender session and explicitly authorize a new blank synthetic scene. Do not open an existing Blender project with this tool. Frame range and animation are set on the new scene only. No file is written by default.

Example, which creates an in-memory camera plus target:

```bash
blender --background --factory-startup --threads 2 --python-exit-code 2 --python scripts/build_dolly.py -- --create-blank-test-scene --start-position -3 -6 2.5 --end-position 2 -4 1.8 --target 0 0 1 --lens-mm 45 --start-frame 1 --end-frame 49
```

To save an actual reusable .blend in a new directory, append --save-blend --output-dir NEW_DIRECTORY. To render tiny synthetic preview frames, append --render-demo and --output-dir NEW_DIRECTORY. The demo adds original geometric test objects and fixed area lights, then renders 96×96 pixels at the start, integer midpoint, and end with Cycles CPU, at most two threads and eight samples. Existing output directories are refused. The directory must be explicitly chosen and must not exist. Neither save nor render happens unless requested; no existing project is opened, imported, relit or rewritten.

Run the included structural and preview comparison tests:

```bash
blender --background --factory-startup --threads 2 --python-exit-code 2 --python scripts/test_dolly.py
```

Tests check actual evaluated camera positions and optical-axis alignment, easing at quarter points, constant focal length, unchanged startup scene, and distinguishable synthetic rendered frames. This is a motion prototype, not evidence of subject animation, cinematographic quality, freedom from obstructions, or compatibility with a different project's scene scale. Inspect the intended artwork separately before adapting a camera in an authorized copy.
