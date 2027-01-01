---
name: blender-leaf-unfurl-study
description: Build a fresh synthetic Blender segmented leaf spine with smoothly unfolding keyed local hinges and verify evaluated segment lengths and connection continuity.
---

# Blender Leaf Unfurl Study

Use an existing local Blender 4.x executable to study an original stylized
leaf unfolding through a simple segmented mesh chain.

```sh
blender --background --factory-startup --disable-autoexec --python-exit-code 2 --python scripts/study.py -- --segments 5 --length 0.4 --curl-deg 30 --frames 49 --fps 24
```

Each synthetic leaf segment is a tapered diamond-shaped planar mesh along
its local +X axis. Its endpoint connects to the next segment's origin via
parented transforms. The root stays fixed and each subsequent segment
begins with the requested positive local Y curl, easing down to zero as
the sequence unfolds. Cubic smoothstep supplies the per-frame keyed angles.
This is a stylized folding spine, not botanical growth, tissue dynamics,
a smooth deforming surface, self-collision handling or a realistic leaf.

At every integer frame the script evaluates segment world transforms and
measures adjacent hinge endpoint separation, segment length error, root
motion, local angle agreement reconstructed from neighboring world-space
directions, and final straightened tip reach. The report begins with
`LEAF_UNFURL_REPORT=`. A passing report means the declared hinge chain
stayed connected at sampled times, not that it is aesthetically convincing
or that the actual material surface will remain continuous between mesh
segments. For production, inspect the rendered material, silhouette,
self-intersection, texture, topology and movement in the intended scene.

Bounds: 3–8 segments, segment length 0.15–1 world units, local curl
15–40°, 25–121 frames, 12–60fps. Fresh background factory-startup,
disable-autoexec and no existing loaded project enforced. No render,
project save, outside assets, network, package installs or paid tools.
