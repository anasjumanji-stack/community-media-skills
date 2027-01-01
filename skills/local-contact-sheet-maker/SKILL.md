---
name: local-contact-sheet-maker
description: Extract actual frames from one explicitly authorized local MP4 at 2–20 selected times and make a labeled PNG contact sheet for visual review. Use for sampled frame inspection, not full-motion quality assurance, OCR, editing, or publication.
---

# Local contact sheet maker

Use after identifying the actual exported MP4 and the specific times that need inspection. The helper extracts each requested frame independently using locally available FFmpeg and FFprobe, resizes it without cropping to a fixed cell, and assembles a labeled in-memory sheet with already available Pillow. If any dependency or sample is unavailable, stop and report it; do not install tools or retrieve images from another source.

Specify an authorized project root, a single relative MP4 path inside it, two to twenty increasing times at least one millisecond apart within its actual video duration, and optional contact-sheet dimensions. The output is **PNG bytes on stdout**; the helper never writes a file or edits the MP4. Redirect only to an explicitly authorized new local output path:

```bash
python scripts/make.py --root ./authorized-project --video final.mp4 \
  --times 0.5 4.0 8.5 12.0 --columns 4 --cell-width 240 --cell-height 320 \
  > ./authorized-output/contact-sheet.png
```

The shell, not the helper, creates or truncates the redirect destination; check the destination and do not overwrite an existing artifact without authorization. The labels are requested times, and FFmpeg obtains the first decodable frame at or just after each seek; they are not frame-accurate presentation-timestamp claims. Final frames are actual decoded video images, with container display rotation honored by FFmpeg where supported; their aspect ratio is preserved and empty cell margins are letterboxed.

Review the resulting sheet for the requested sampled shots, framing, graphics, and transitions near the chosen times. This sheet does not prove continuous movement, absence of duplicated images, audio fidelity, text legibility, safety, rights, complete scene coverage, or acceptable final quality. Inspect playback and exact frames separately where those matter. Do not download media, infer missing frames, modify the video, schedule, upload, publish, or access accounts.

The helper reads only one bounded regular MP4 through safe POSIX no-follow descriptors, forces the MP4 demuxer, disables external references and network protocols, constrains media and sheet size and decoding time, and emits no partial sheet if a sample fails. Exit 0 emits a complete PNG; failures return nonzero and JSON diagnostics on stderr. No installs.
