---
name: blender-camera-pan-reveal-study
description: Build a fresh synthetic Blender fixed-position camera pan with keyed yaw to reveal a second stationary subject, checking actual projected bounds and unchanged lens and location.
---

# Blender Camera Pan Reveal Study

Use an existing local Blender 4.x executable for a camera rotation
rehearsal distinct from a pedestal, dolly, follow or orbit.

```sh
blender --background --factory-startup --disable-autoexec --python-exit-code 2 --python scripts/study.py -- --yaw-deg 35 --frames 49 --fps 24
```

A portrait perspective camera remains at world origin, level, with fixed
lens. Its yaw rotates smoothly around the vertical world Z axis from a
primary stationary cube to a second cube placed at the selected yaw
bearing. The second marker begins entirely beyond the right edge and
enters near the center at the end; the first marker moves out left.
Yaw uses cubic smoothstep per-frame keys with linear interpolation
between keys. Camera translation, elevation, pitch, roll and lens stay
unchanged.

The script evaluates camera and object transforms on every integer frame,
uses Blender's projection of all eight corners of each cube, verifies
constant camera position and lens, actual yaw progression, stationary
subjects, monotonic center motion, initial primary/end secondary centered
framing and the opposite marker leaving/entering frame. Report prefix:
`PAN_REVEAL_REPORT=`. Bounds indicate projected geometry only, not
actual rendered visibility, occlusion, motion blur, composition quality,
storytelling effectiveness or continuity across other cuts. Check the
production scene and actual video before adapting the idea.

Bounds: yaw 30–50°, frames 25–121, FPS 12–60. Fresh background
factory-startup and disable-autoexec required, existing project refused.
No render, project save, outside assets, network, package installs or
paid resources.
