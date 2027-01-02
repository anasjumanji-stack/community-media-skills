---
name: local-registered-zone-activity-review
description: Compare native RGB PNG sample activity in a reviewer-marked moving-prop region and disjoint static control after explicitly supplied integer translation alignment.
---

# Review localized activity against a static control

Use 3–12 actual same-shot frame PNGs and independently verified matching integer translations dx,dy relative to the initial image. Mark a prop activity region and a disjoint static control rectangle on the baseline: [left,top,right,bottom) native coordinates. Both rectangles shift identically by each frame's supplied offset; never infer registration, resize or track. Choose a maximum-channel RGB difference threshold (1–255), minimum target changed-pixel proportion, a lower maximum control changed-pixel proportion, and maximum interval in milliseconds.

For each adjacent sample, compare corresponding pixels: the greatest absolute difference between their three RGB channels determines whether a pixel reaches the threshold. TARGET_ACTIVITY_WITH_STABLE_CONTROL means the target reaches its minimum and control remains within its limit. CONTROL_UNSTABLE prevents attributing activity; TARGET_LOW_ACTIVITY means the target is below its threshold with stable control. Missing observations or excessive intervals yield UNKNOWN. Incorrect translation, rotation, zoom, parallax, illumination, local dissolve, occlusion, noise and action between samples may invalidate the inference. This is not semantic motion detection, visual approval, continuity proof, or a medical review; independently inspect playback.

Manifest keys: target_rect, control_rect, rgb_delta, target_min_fraction, control_max_fraction, max_gap_ms, frames. Frame keys: index, time_ms, image, offset. Distinct regular PNG basename; use null for both image and offset when evidence is unavailable. Baseline offset must be [0,0] if available. Strict increasing frame/time, same native dimensions, ROI ≤512×512, no out-of-bounds crop. RGB8 PNG, ≤2048×2048, ≤4 MiB each. Animation, transparency, color-profile or transfer metadata excluded. Existing local Pillow; no installer, download, bundled third-party source, network, edits or uploads.

```sh
python scripts/review.py --root ./authorized-frames < observations.json
python -B -m unittest discover -s scripts -v
```

Exit 0 measured including review flags, 1 UNKNOWN, 2 invalid input. Independently written using documented [Pillow Image API](https://pillow.readthedocs.io/en/stable/reference/Image.html); separately installed [Pillow MIT-CMU license](https://pillow.readthedocs.io/en/stable/about.html).
