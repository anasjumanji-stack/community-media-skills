---
name: blender-gesture-arc-study
description: Build a new original synthetic Blender two-link arm and hand proxy with an eased reaching, pointing and returning gesture. Use for local animation blocking and end-effector motion studies without human scans, mocap or existing character assets.
---

# Blender gesture arc study

Create an independent stylized two-link arm study. A fixed shoulder root, articulated upper arm and forearm, and simple hand proxy trace a visibly eased gesture arc. This is a **planar joint animation** prototype, not inverse kinematics to a world target, anatomical motion capture, a lifelike hand or a complete character rig. Do not replace an established character with this proxy without authorization.

## Create a new study

Use the Blender Python module `scripts/gesture_arc.py` with an explicit local collection. It creates only unique new objects, mesh data, materials, and actions, and rejects conflicting names. It does not change existing art, scene frame range, FPS, camera or render settings.

```python
import sys
sys.path.insert(0, "/path/to/blender-gesture-arc-study/scripts")
from gesture_arc import create_gesture_study
study = create_gesture_study(
    bpy.context.collection, name="ReachStudy", mode="point",
    upper_length=.85, forearm_length=.76,
    rest_shoulder=45, rest_elbow=-80,
    target_shoulder=-12, target_elbow=-12,
    frame_start=1, frame_end=96, hold_fraction=.2, key_step=2
)
```

`mode` is `reach` or `point`; both extend and return, with different proxy hand silhouettes. Optional values: opaque ASCII name 1–40 characters, segment lengths .2–3.2 Blender units, `thickness` .05–.25 (radius relative to the smaller segment length), shoulder angles -120..120 degrees, elbow angles -150..150 degrees. Frames 1–100000, span 24–360, hold fraction .10–.40, key step 1–8. A minimum sample density is enforced. The custom rest and target angles determine the hand path, not an exact external target location; avoid implausible bends and test contact in the actual scene.

The new root is at origin. Both segment axes begin in +X, rotate around local Y, and the elbow inherits shoulder rotation. Positive Y rotation lowers the X axis toward -Z. The end-effector empty is at the end of the forearm; inspect its evaluated world position for motion path and contact timing. Smoothstep keys define rest → eased extension → hold → eased return → rest. Dense joint keys with linear interpolation approximate the curve. No camera animation is added.

Review the actual intended character or scene independently: shoulders, contact with props, occlusion, grip, elbow limits, timing and silhouette. This synthetic test does not establish human-normal gesture biomechanics or cinematic quality. For a character rig, transfer only the blocking concept through an authorized rig workflow.

Run isolated synthetic tests in a fresh background Blender invocation:

```bash
blender -b -t 2 --python-exit-code 1 -P tests/test_gesture.py
```

Optionally set `GESTURE_TEST_RENDER_DIR` to an existing empty local folder to render three tiny fixed-camera PNGs. The test refuses overwrite, never saves a Blender project, and uses no external assets or downloads.
