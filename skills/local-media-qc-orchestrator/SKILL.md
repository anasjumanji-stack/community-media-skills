---
name: local-media-qc-orchestrator
description: Run a bounded suite of sibling local media-review skills on one explicit authorized MP4 using a supplied delivery profile, collect their actual JSON outcomes, and fail review on incomplete or flagged checks. No editing, uploads, or release approval.
---

# Local media QC orchestrator

Use within this collection's verified checkout when a final MP4 and explicit delivery criteria are available. The helper invokes only fixed, sibling local review scripts (preflight, frame cadence, aspect metadata, full-stream loudness, audio/video timeline, sharpness and edge candidates), not commands chosen by the manifest. It collects actual returned reports; it neither certifies visual quality or copyright nor authorizes publication. Do not run a script from an unverified checkout, or use this on unrelated private media.

Require an explicit authorized current project directory and existing relative video path under it (no traversal, hidden components or symlinks). The thresholds below are illustrative, not social-platform requirements.

```json
{
  "root":"authorized-project","video":"candidate.mp4",
  "width":720,"height":1280,"fps":"24","display_ratio":"9:16",
  "min_seconds":20,"max_seconds":60,"max_onset":1,
  "cadence_tolerance_ms":"1.0","aspect_tolerance_percent":"0.5",
  "min_lufs":"-60.0","max_lufs":"0.0","max_true_peak":"-0.1",
  "min_overlap_percent":"99","max_start_delta_ms":"80","max_end_delta_ms":"80","max_discontinuity_ms":"5",
  "sample_times":[0.2,4,8],"analysis_long_edge":480,"min_laplacian_variance":0,
  "border_threshold":16,"border_fraction":0.95,"border_extent":0.2
}
```

```sh
python path/to/local-media-qc-orchestrator/scripts/run.py < approved_profile.json
```

The manifest must contain exactly the documented fields. All numeric values are bounded; sample times are strictly increasing and less than declared maximum duration. Local FFmpeg/FFprobe and optional installed Pillow are required by the sibling tools. If dependencies, actual media metadata, full stream measurement or a sibling check is missing/unavailable or flags review, the aggregate is **review**, not pass. Child reports may contain measured warnings and should be interpreted with their own skill guidance; no automatic retries or repairs. Individual child timeouts are 130 seconds with total run deadline 600 seconds. JSON stdout only. The helper performs no file writes, normalization, cropping, encoding, uploads or external requests. Exit 0 means every invoked technical check returned exit 0 and parseable JSON; exit 1 means at least one review/unavailable; exit 2 means malformed profile. Actual motion, source permission, precise recitation/linguistic evidence, subtitles, QR, identity, queue capacity and release checks remain separate.
