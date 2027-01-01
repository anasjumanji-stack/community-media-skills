---
name: blender-curtain-part-reveal-study
description: Build a fresh synthetic Blender stage with independently keyed articulated curtain panels, checking evaluated central gap, attached top and bottom hinge edges, and fixed camera.
---

# Blender Curtain Part Reveal Study

Use an existing local Blender 4.x executable to rehearse a stage reveal
through moving curtain geometry rather than camera movement.

```sh
blender --background --factory-startup --disable-autoexec --python-exit-code 2 --python scripts/study.py -- --frames 49 --fold-deg 65 --segments 5
```

Two independently animated curtain sides consist of vertical rectangular
segments hinged along their adjoining vertical edges. Outer top anchors
remain fixed at X ±1.5. Each side starts flat and folds into a zig-zag as
it retracts from the middle. Alternating absolute fold angles are created
through local parent rotations; the right side starts slightly later
than the left. A stationary floor and small stage marker sit behind
the curtains. This is an articulated accordion proxy, not actual fabric,
cloth simulation, fabric rail mechanics, physics, general collision
detection, or seamless/smooth textile deformation.

The script samples evaluated world transforms every frame, measuring
the horizontal central opening, fixed outer anchors, adjacent top and
bottom connection gaps, and constant camera pose/lens. It checks the
initial closed gap, monotonic opening and final separation against the
prescribed fold geometry. Report prefix: `CURTAIN_PART_REPORT=`.
A passing report establishes sampled proxy geometry only, not that
the marker is actually visible in rendered imagery or that fabric folds
are physically convincing. Review real cloth, folds, collisions and
rendered staging before adapting to production.

Bounds: 25–121 frames at 24fps, 45–75° fold angle, 3–8 segments per side.
Fresh background factory-startup and disable-autoexec required, loaded
projects refused. No rendering, project save, outside assets, network,
installation or paid tools.
