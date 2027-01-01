---
name: scene-motion-audit
description: Sample local video artwork to flag low-motion stretches, repeated pixels, and weak declared shot transitions for manual visual review.
---

# Scene motion audit

Use this diagnostic when an original animation or educational video should contain real object motion and distinct scene compositions. It needs Python 3.10+ and locally installed FFmpeg/FFprobe. It does not author media, change files, install software, or upload footage.

1. Select one explicitly authorized final video. Declare intended scene windows if available using a local JSON file such as:

   ```json
   [
     {"start": 0, "end": 4},
     {"start": 4, "end": 8},
     {"start": 8, "end": 12}
   ]
   ```

   Times are seconds and windows must be nonoverlapping. Exclude intentionally static call-to-action tails from declared artwork windows.
2. Choose a central crop that excludes overlays only when appropriate. Default crop is normalized `x=.10,y=.20,w=.80,h=.65`; the full frame is `--crop 0 0 1 1`.

   ```bash
   python skills/scene-motion-audit/scripts/audit.py render.mp4 --sample-fps 4 --segments scenes.json
   ```

3. Inspect low-motion spans, exact repeated samples and declared scene boundary differences. A low-motion crop is a review flag, not automatic proof of a defect. A camera pan, fade or moving type may produce high change without story-driven object motion.
4. Open the actual frames at flagged start/middle/end times. Inspect perspective, foreground/midground/background, purposeful physical motion, new visual information, reading time and legibility.
5. Rework weak scenes rather than relying exclusively on camera zoom, superficial recoloring or re-encoding. Test the new final media again.
6. A successful diagnostic returns `REVIEW_REQUIRED`, never a publication pass. Exact matching samples do not prove unauthorized copying; distinct samples do not prove originality.

The diagnostic accepts explicit MP4/MOV files up to 2 GiB and 30 minutes, forces the MOV demuxer, disables external track references and rejects symbolic links. Thresholds and sampling rate are adjustable. Review the entire finished work, especially scene transitions. Keep actual private project evidence outside any public skill repository.

