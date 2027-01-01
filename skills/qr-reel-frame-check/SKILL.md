---
name: qr-reel-frame-check
description: Independently decode the QR in three explicitly selected frames of an authorized local MP4 and compare each payload exactly to an expected HTTPS URL. Use for final reel QR quality assurance, not for generating, uploading, following, or publishing links.
---

# QR reel frame check

Use after the final video has been exported, not on a QR source image or draft overlay. An independently verified public destination must be supplied by the user or authorized publishing workflow. This check does **not** verify the destination's existence, identity, accessibility, or public status.

1. Select the explicit project root, one relative MP4 path within it, the exact expected HTTPS URL, and three increasing timestamps inside the intended QR display interval. Space them at least 0.5 seconds apart. For a six-second tail, choose early, middle, and late in the tail rather than its boundaries.
2. Run the local helper using FFmpeg, FFprobe, and OpenCV QR decoding already available in the environment. It requires safe POSIX no-follow file descriptors accessible by child processes. Do not install anything or work around a missing decoder.

   ```bash
   python scripts/check.py --root ./authorized-project --video final.mp4 \
     --expected-url 'https://example.com/reel/demo/' --times 6.5 8.0 9.5
   ```

3. Require exit 0 and three independent exact matches before treating the encoded QR as verified. A missing, mismatched, multiple detectable/ambiguous, unreadable, or unavailable QR fails closed. A successful decode at only one or two frames does not suffice. The helper compares the exact URL string, including trailing slash, path case, query, fragment and percent encoding; it never normalizes or visits it. An unexpected payload is not printed.
4. Report which requested samples passed or failed; do not claim any public video was published from this check. If the helper is unavailable, say so and leave verification pending. Do not generate a new QR, edit video, upload, schedule, publish, or change account settings.

The script opens one regular local MP4 read-only, rejects traversal, symlinks, hidden video paths, invalid timestamps and non-HTTPS URLs, constrains media length, dimensions and subprocess runtime, and never scans folders, writes files or uses network access. It extracts each frame separately at or just after the requested timestamp. QR detection is not proof that no undetectable code exists elsewhere in the frame. A static QR legitimately yields the same payload at each sample; this does not constitute a motion audit.
