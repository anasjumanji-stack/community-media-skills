---
name: blender-sliding-panel-motion-study
description: Build a fresh synthetic Blender sliding panel with a world-space limit-location rail constraint, eased movement and end stops, then verify evaluated component positions.
---

# Blender Sliding Panel Motion Study

Use an existing local Blender 4.x executable for a simple rail-bound prop
motion study.

```sh
blender --background --factory-startup --disable-autoexec --python-exit-code 2 --python scripts/study.py -- --travel 2 --move-frames 24 --stop-frames 6
```

A rigid rectangular slab slides along world X from zero to the requested
travel distance, with fixed Y and Z. A Blender Limit Location constraint
sets both ends of X travel and locks Y/Z. A synthetic rail strip provides
a geometric reference. The keyed commands intentionally start slightly
before the lower stop, end slightly beyond the upper stop, and include
small off-axis offsets. The actual constraint clips them. The travel
phase uses cubic smoothstep position keys and linear in-between
interpolation, with hold intervals at both ends.

The script reads evaluated world transforms on all integer frames,
checking rail bounds, both stops, stationary holds, monotonic travel,
off-axis locks, and expected clamped position. It also compares first/last
travel sample speed to peak speed for easing. Read the
`SLIDING_PANEL_REPORT=` JSON. This is a transform study, not a mechanical
collision or force simulation, physical motor design, or rendered
quality assessment. Check actual slab thickness, rail geometry, clearances,
obstacles, motion timing and rendered result before adapting.

Bounds: travel 0.5–4 world units, movement 12–120 intervals, end-stop
holds 2–30 intervals, fixed 24fps. Fresh factory background and
disable-autoexec required; loaded projects refused. No rendering,
save, outside input, network, paid tools or packages.
