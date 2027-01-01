---
name: blender-expression-blink-study
description: Build an original isolated Blender cartoon face study with deterministic blink and expression shape-key animation. Use for local animation timing, eyelid silhouette and facial pose prototyping without scans or existing character assets.
---

# Blender expression and blink study

Use this helper to prototype eyes and facial expression timing with a newly authored, deliberately simple primitive cartoon face. It is not a likeness generator, face scan, complete character rig, physical eyelid simulation, lip-sync system, or guarantee of lifelike emotion. Do not substitute this study mesh for a user's established character without authorization.

## Create a new independent study

In a Blender Python environment import `scripts/expression_study.py`. Pass an explicit local collection. Only newly named objects, meshes, shape keys and materials are made; existing same-name data is rejected. The module does not change the camera, lights, frame range or render settings, or modify existing objects. Use a separate study collection/project for experiments.

```python
import sys
sys.path.insert(0, "/path/to/blender-expression-blink-study/scripts")
from expression_study import create_expression_study
study = create_expression_study(
    bpy.context.collection, name="FaceStudy", seed=17,
    frame_start=1, frame_end=96, blink_frames=(15, 68),
    blink_half_width=3,
)
```

Name must be a new opaque ASCII identifier of 1–40 characters; seed is an integer 0–65535. Frames are 1–100000, span 12–600 frames. Blink centers are a sequence of up to 24 strictly increasing integers, at least two closed/open transition widths apart and contained in the interval. Half width is 1–12 frames. Change the centers to suit dialogue, beat or reaction; an empty list disables blinking.

The two eyes each have an open-to-closed deformation shape key driven by explicit open, close and reopen keyframes. The geometry squashes visible graphic eye layers vertically, so it is a stylized blinking silhouette rather than anatomically simulated lids. The mouth and brows have separate `Smile` and `Concern` shape keys; a neutral → smile → neutral → concern → neutral pose study is keyframed across the interval. Keyframes use linear interpolation for inspectable sampling; edit timing and easing on the **new** study when appropriate. Seed changes subtle proportions and color variation consistently.

Review actual evaluated geometry across a closed blink and expression beat; eyes should reopen, head/root should not move, and mouth/brows should have distinct poses. Check the final scene's lips, lids, eye contact, camera and occlusion separately. This does not establish that a rendered character expresses realistic feelings or speech.

Run isolated tests in a fresh background Blender process:

```bash
blender -b -t 2 --python-exit-code 1 -P tests/test_expression.py
```

Optionally set `EXPRESSION_TEST_RENDER_DIR` to an existing empty local directory to create small synthetic fixed-camera PNGs for open, closed and expression poses. The test refuses to overwrite output or save a project; no external action or download is performed.
