---
name: frame-luminance-jump-review
description: Review ordered, explicitly supplied sampled-video luma measurements for large changes, opposite-direction jumps, and insufficient sampling coverage. Use to flag abrupt brightness changes for actual visual review, not to certify flashing or medical safety.
---

# Frame luminance jump review

Use on an authorized video when a measured frame-to-frame mean-luma trace already exists. The trace must refer to the same final render, use one consistent whole-frame 8-bit luma measurement method, and include exact sampled time positions. Do not substitute a script, inferred brightness, or sample from another video.

Run the offline standard-library helper:

```sh
python scripts/review.py < measured_luma.json
```

```json
{"duration_ms":1000,"max_sample_gap_ms":100,"jump_threshold":40,"reversal_window_ms":300,"samples":[{"time_ms":0,"mean_luma":45},{"time_ms":100,"mean_luma":60},{"time_ms":200,"mean_luma":115}]}
```

All samples must be strictly increasing, with times within the declared duration and mean luma 0–255. Choose the maximum sampling gap, large-step threshold and reversal window explicitly for this review. The tool flags mean-luma steps equal to or above threshold, opposite-sign large steps within the chosen interval, and leading/internal/trailing gaps larger than the chosen sampling spacing. It does not infer what happened between samples; missing sections are coverage flags, not confirmation of normal brightness. A legitimate cut can cause a large step; review playback rather than automatically replacing the cut.

This is a whole-frame statistical screen. It cannot reliably detect localized flashing, color-only patterns, instantaneous events between frames, or prove compliance with any accessibility, broadcast, or health standard. Never certify a video medically safe from this report. Review actual export and applicable requirements independently. No media decoding or modification here, no network, no publication.

Bounded input: 2 MiB, 20,000 samples, integer milliseconds within 3 hours, finite values and exact schema. Exit 0 = none of the selected screening flags; exit 1 = review findings; exit 2 = invalid input. Output JSON reports counts and at most 500 examples per category.
