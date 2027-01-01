---
name: blender-motion-path-sample-review
description: Create a fresh synthetic Blender keyframed object and camera path, sample evaluated world-space positions every frame, and flag stationary, camera-only or large-step movement.
---

# Blender Motion Path Sample Review

Use an existing local Blender 4.x executable to study the difference between
actual object translation and camera-only movement. This creates a small
fresh scene, samples real evaluated animation positions, and exits. It does
not render or load/save an existing project.

```sh
blender --background --factory-startup --disable-autoexec --python-exit-code 2 --python scripts/study.py -- --mode smooth --frames 49 --fps 24 --max-step 0.3 --epsilon 0.0001
```

Three synthetic study modes:
- smooth: one cube moves along a continuous curved path with eased progress.
- camera-only: a stationary cube and translating camera. The object path
  should be classified separately from visible camera motion.
- jump: as a diagnostic negative example, the cube has a deliberate abrupt
  positional offset at midpoint, which should produce a large sampled step
  under the default threshold. This is not an example of good animation.

The script bakes real location keyframes for both objects, samples evaluated
world positions at every integer frame, computes total path length,
largest inter-frame displacement, count of moving transitions, longest
stationary run and frame intervals exceeding max-step. Step threshold and
epsilon are in the caller's chosen scene units per sample/frame, so adjust
them for scale, frame rate and purpose. Epsilon is the minimum displacement
counted as movement. A large step is a proxy discontinuity flag, not proof
of an error: an intentional cut or rapid action may be valid.

Output uses `MOTION_PATH_REPORT=` JSON. The study reports classification
(object_motion, camera_only, or stationary), sampled steps and whether
the synthetic data evaluated as designed. It cannot verify rendered
visibility, deformation, rotation-only action, rig motion, material changes,
collision, actual scene quality, or originality. A scene may have compelling
action even when a given object's origin does not move. Always inspect
the actual rendered sequence before delivery.

Bounds: odd 25–241 frames, FPS 12–60, epsilon 0.000001–0.01, max-step
0.01–5 world units. The tool refuses nonbackground, missing factory-startup
or disable-autoexec switches, or an existing loaded project. No save/output
path, external media, external commands from the study, networking,
installation or paid resources.
