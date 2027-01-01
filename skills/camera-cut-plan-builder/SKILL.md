---
name: camera-cut-plan-builder
description: Generate a deterministic draft perspective camera look-at position and framing distance for supplied bounded 3D subjects and planned wide, medium, or detail shots.
---

# Camera Cut Plan Builder

Use this offline Python 3.9+ calculation when planning cuts in an original
3D sequence. It returns camera positions and projected bounding rectangles,
not rendered footage or animation.

```sh
python scripts/build.py shots.json
```

Example fictional subject:

```json
{
  "version":1,
  "aspect_ratio":0.5625,
  "vertical_fov_deg":45,
  "inclination_deg":15,
  "safe_frame":{"left":0.10,"right":0.90,"bottom":0.12,"top":0.86},
  "shots":[
    {"shot_type":"wide","subject":[0,0,1],"half_extents":[1,0.5,0.6],"azimuth_deg":35},
    {"shot_type":"detail","subject":[0.4,0,1.2],"half_extents":[0.2,0.15,0.12],"azimuth_deg":80}
  ]
}
```

## Coordinate conventions

- Z-up right-handed world, consistent caller-defined length units.
  Subject point is the center of an axis-aligned bounding box; positive
  half_extents are distances from center along world X/Y/Z. Supply a smaller
  actual detail subject box for a detail shot, not a crop of the wrong object.
- Global vertical FOV and inclination from horizontal stay fixed; azimuth is
  the outward camera direction measured from +X toward +Y. The camera
  looks toward the exact subject center, with zero roll and an explicit
  world-derived up vector. Aspect ratio is output width divided by height.
- The safe rectangle is normalized to [0,1], bottom-left origin, and must
  contain frame center. The tool conservatively fits all eight box corners
  into the largest centered rectangle inside that frame. Wide, medium and
  detail use 55%, 75%, and 90% of those centered half-dimensions respectively.
  This is an upper bound on occupancy, not a promise of filling that area.
- The algorithm computes the minimum perspective distance satisfying each
  corner and leaves a small numeric margin. It reports the world-space
  camera position, look-at target, up vector, distance and projected box
  rectangle. Use these as draft values in your 3D renderer.
- Verify clipping planes, collision/occlusion, actual mesh bounds, animation,
  lighting, composition, focal length/sensor conversion and renderer
  coordinate conventions yourself. For a moving object, supply swept bounds
  or review framing over the rendered sequence. The tool cannot establish
  visible action, motion, scene originality or suitability of a cut.

One local JSON file up to 128 KiB and 200 shots. Input values must be finite
and bounded, no negative or zero extents. No symlinks, hard links or parent
traversal. Standard library only, no writes, external commands, renderer,
network or package install. Exit 0 returns a mathematical draft; exit 2
returns invalid/unsupported input. Use a trusted stable POSIX workspace.
