---
name: blender-camera-fixed-focal-reveal-study
description: Build a fresh synthetic Blender foreground-occluder reveal with fixed camera and lens, measuring actual projected bounding rectangle overlap as a geometric occlusion proxy.
---

# Blender Camera Fixed Focal Reveal Study

Use an existing local Blender 4.x installation to study a reveal created by
scene-object motion rather than a camera pan, zoom, dolly or focus pull.

```sh
blender --background --factory-startup --disable-autoexec --python-exit-code 2 --python scripts/study.py -- --frames 49 --fps 24 --travel 1.6
```

A stationary perspective camera views a stationary small cube behind a
closer rectangular opaque panel. The foreground panel begins centered in
front of the subject, then slides horizontally to reveal it. The camera
location, orientation and lens never change. The panel uses independently
keyed smoothstep translation with linear between-key interpolation.
Depth order and target framing remain constant.

At every integer frame, the script evaluates actual Blender transforms
and projects all box corners into normalized frame coordinates. It computes
the rectangle intersection area divided by the target's projected bounding
rectangle area. Expected start coverage is one and final coverage zero;
between them the overlap proxy should not increase. Actual foreground
world displacement, target/camera immobility, lens, depth order and
projection coverage are checked. Report prefix:
`FIXED_FOCAL_REVEAL_REPORT=`.

**Important:** Rectangular projected overlap is a geometric proxy only,
not rendered occlusion, pixel coverage, object transparency, shadow,
visibility, depth-of-field quality, collision or story quality. Even
complete projected bounding rectangle coverage does not generally prove
that one complex mesh hides another. This example uses an axis-aligned
simple panel and box to narrow that ambiguity. Adapt only after verifying
the actual rendered scene, alpha/material, silhouette and intended
timing. No render is performed here.

Bounds: 25–121 frames, FPS 12–60, panel travel 1.3–2.5 world units.
Fresh background factory-startup and disable-autoexec required; loaded
projects refused. No rendering, project save, outside assets,
network requests, package installs or paid tools.
