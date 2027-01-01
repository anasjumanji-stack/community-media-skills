---
name: blender-runoff-channel-flow-study
description: Build an original curved downhill Blender channel and multiple distinct geometric runoff markers with actual evaluated centerline, clearance and passage timing checks. Use for illustrative flow-direction motion, not fluid dynamics, engineering, or existing scene editing.
---

# Runoff channel flow study

Create a synthetic curved, descending channel with a visible bed and raised banks. Several distinguishable bead markers advance on a prescribed analytic centerline. Each sphere center is kept one radius plus a small fixed clearance above the bed reference, and the start parameters distinguish their passage timing. Tests check actual evaluated marker positions and clearance against this centerline reference.

This is a geometric visualization tested on Blender 4.3.2, not fluid dynamics, runoff prediction, channel engineering, drainage design, collision simulation or calibrated measurement. Each bead is a marker, not a simulated water parcel.

Choose 24–120 frames, 3–6 markers, length 2–4 units, vertical drop .4–.9 units, channel width .28–.55 units, lateral curvature amplitude .25–.55 units, and bead radius .035–.065 units. The markers start on distinct ordered path parameters and advance by .50, remaining inside the path. They move with prescribed constant parameter velocity, not gravitational acceleration. The bed geometry samples the same analytic centerline.

Use a fresh background factory-startup session with explicit authorization for a synthetic scene. Do not open an existing project. No files are written by default.

```bash
blender --background --factory-startup --threads 2 --python-exit-code 2 --python scripts/build_channel.py -- --create-blank-test-scene --frames 49 --markers 5 --length 2.8 --drop .65 --width .42 --amplitude .40 --radius .055
```

Append --render-demo --output-dir NEW_DIRECTORY for three 96×96 fixed-camera previews (Cycles CPU, two threads, eight samples), or --save-blend --output-dir NEW_DIRECTORY for a new animated .blend. The directory must not exist. Run actual tests:

```bash
blender --background --factory-startup --threads 2 --python-exit-code 2 --python scripts/test_channel.py
```

Verify evaluated marker reference clearances and distinct passage timing. These checks do not establish physical performance, safe water management, engineering capacity, or image quality.
