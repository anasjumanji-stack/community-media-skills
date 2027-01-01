---
name: asset-duplicate-review
description: Review explicitly selected local media assets for exact byte duplicates and optional still-image similarity candidates; produce a non-destructive review report, never automatic cleanup.
---

# Asset duplicate review

Use this when an authorized list of generated or owned media files may contain repeated artwork, clips, captions or other duplicate assets. Exact duplicate bytes and visually similar images are different findings; neither establishes copyright status, scene uniqueness, or permission to delete.

## Workflow

1. Get the explicit list of files the user authorized and the project directory containing them. Do not discover files recursively, expand globs, scan a whole library, open hidden files, or read credentials/private data. Operate from the authorized project working directory, and choose an explicit root within it.
2. Run the local read-only helper, passing each relative path separately. It accepts no URL, command, wildcard or network source. Exact hashes require only Python 3. Optional still-image comparison uses Pillow **only if already installed**, not a dependency installation.

   ```bash
   python scripts/review.py --root ./selected-assets --file first.png --file second.png --file final.mp4 --similarity
   ```

3. Read the JSON report. Exact SHA-256 matches are duplicate bytes; similar-image candidates are a low-resolution grayscale difference hash with a conservative distance and aspect-ratio check. Inspect candidates manually using only the authorized files. A renamed or recompressed image can look similar without sharing bytes; a match cannot prove reuse, ownership or intention. Motion, subtitles and recitation rights need their own verification.
4. Report exact groups, candidate pairs, skipped/error entries, and limitations. Treat changed-during-read, symlinks, special files, inaccessible or oversized inputs as errors rather than substituting broader scans. The helper is deliberately POSIX-only where directory-relative no-follow opens are available; otherwise stop and explain the limitation rather than weakening the path checks.
5. Keep both originals. This skill does not move, rename, replace, delete, upload, contact anyone or change permissions. Separate user authorization is required for a subsequent cleanup action.

The script emits one JSON document to stdout, reads at most 100 explicitly listed media files (256 MiB each, 1 GiB total), and limits optional image decoding to 16 million pixels per still. Exit 1 means an entry failed; exit 2 means the root/list or platform failed validation. Similar-image comparison may be unavailable; exact hashing still works.
