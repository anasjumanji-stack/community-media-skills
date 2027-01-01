---
name: scene-depth-layer-review
description: Review explicit animation shot plans for foreground, midground and background depth, projected layer coverage, overlap ordering and independent object action declarations. Offline planning review, not visual render inspection or quality certification.
---

# Review scene depth and motion plans

Use this for original animation storyboard and scene planning, before actual render review. A foreground object, midground interaction and background environment should form a meaningful depth hierarchy, not just a camera zoom over a still. Adapt shot compositions to the story; not every good cinematic shot needs literal foreground occlusion. This helper reports missing or contradictory declarations, not artistic failures.

Provide explicit numeric **planned** depth fractions (0 nearest, 1 farthest), projected coverage percentages of the frame from 0 to 100 before occlusion, and action declarations for each layer. Null is unknown, never zero. Coverage may sum above 100 due to occlusion. Pairwise overlaps are projected intersections, not final visible areas. Declare an opaque front-layer role only when the overlap exists; for no overlap use front null. Use no real characters or asset content in the manifest.

```sh
python scripts/review.py < approved_scene_plan.json
```

```json
{
  "shots":[
    {"id":"shot-1",
     "layers":[
       {"role":"foreground","depth":0.15,"coverage_percent":23,"action":"independent","action_id":"leaves-sway"},
       {"role":"midground","depth":0.48,"coverage_percent":60,"action":"independent","action_id":"object-turn"},
       {"role":"background","depth":0.92,"coverage_percent":100,"action":"static","action_id":null}
     ],
     "overlaps":[
       {"layers":["foreground","midground"],"overlap_percent":8,"front":"foreground"},
       {"layers":["foreground","background"],"overlap_percent":23,"front":"foreground"},
       {"layers":["midground","background"],"overlap_percent":60,"front":"midground"}
     ]}
  ]
}
```

Each shot has 0–3 unique layer roles (missing roles are flagged), and up to three unique pairwise overlap declarations. Use action independent for actual intended within-layer object movement, static for intentional stillness, camera_only when only camera/projection changes, unknown if not decided. Supply a concise opaque action ID only with independent. Missing action ID flags uncertainty. An overlap may be unknown (null amount, null front), and missing pair declarations are flagged for review. Positive overlap must name the physically nearer layer or flag a conflict; overlap larger than either declared projected coverage or below the minimum implied by their total coverage is flagged. This intentionally simple model does not validate volumetric intersections, transparency, depth-varying objects or full compositing.

The tool checks depth ordering, missing/zero/unknown coverage, overlap declarations and whether at least one layer declares independent object action with positive projected coverage (not proven visible after occlusion). A camera-only or static plan is not claimed to contain independent movement. These are **plan checks**, not proof of parallax, model geometry, materials, realistic lighting, motion, cinematic quality or uniqueness. Review the actual frames and within-shot object action separately before presenting a result as finished.

Bounded stdlib JSON stdin (1 MiB, 400 shots), stdout only. No rendering, media or repository reads, network, or publication.
