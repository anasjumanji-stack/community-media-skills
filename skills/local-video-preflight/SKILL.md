---
name: local-video-preflight
description: Verify a local rendered MP4's streams, duration, frame rate, full decode, audio onset, and optional reference-audio preservation before a human release review.
---

# Local video preflight

Use this skill after rendering, before sharing or uploading a video. It needs Python 3.10+ and already-installed FFmpeg/FFprobe binaries. It never modifies source files, contacts a network service, or uploads media.

1. Select an explicit authorized local media file and its intended delivery profile. Never inspect an entire private media directory by default.
2. Specify any necessary dimensions, duration range, frame rate and onset limit. For example:

   ```bash
   python skills/local-video-preflight/scripts/preflight.py render.mp4 --width 720 --height 1280 --min-fps 24 --min-seconds 10 --max-seconds 90 --max-onset 1
   ```

3. If the video must retain a licensed reference recording supplied by the user, add `--reference authorized-reference.wav`. The optional screen compares zero-lag mono waveforms, source length and last two seconds. It does not establish license rights, stereo integrity, perfect timing or lossless equality.
4. Review returned technical errors. A failed inspection is a hold. Do not silently replace audio, crop or shorten required content to force a pass.
5. Treat `technical_status=PASS` only as a local technical gate. Confirm actual art, captions, source permission, intended destination, human approval and platform status separately. Never mark a video published based on the file test.
6. Keep private QA evidence in an authorized workspace. Avoid putting source paths, logs, filenames or hashes containing private information into shared/public artifacts.

The script accepts explicit MP4/MOV media and WAV/MP3 references up to 2 GiB and 30 minutes, forces demuxer types, disables external tracks and rejects symbolic links, excludes attached art from the main video count, does a full decode with a timeout, and restricts FFmpeg input protocols to local files and pipes. It intentionally excludes file paths and raw player stderr from the JSON report.

## Verification

Run `python -m unittest discover -s tests -v` from the collection root. Synthetic fixtures are created in a temporary folder and removed automatically.

