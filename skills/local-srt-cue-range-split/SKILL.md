---
name: local-srt-cue-range-split
description: Extract an explicitly requested contiguous numeric cue-ID range from an authorized existing local SRT, preserving IDs, timestamps and cue text. Offline strict subset, no rebasing, edits or source overwrite.
---

# Extract an exact SRT cue-ID range

Use when the user explicitly chooses inclusive first and last **numeric cue IDs**, not time positions or row numbers. Validate the original complete SRT first. The selected IDs must be present once each, consecutive in source order and numeric value; otherwise refuse rather than approximating. Other source cue IDs may be nonconsecutive, but every ID in the selected interval must exist.

Read only one explicit authorized relative .srt under the working project, through no-follow regular-file access. Emit a new SRT to stdout only; the script never edits the source or writes a destination. Use no-clobber redirection into an explicitly authorized new path:

```sh
(set -C; python scripts/split.py captions/source.srt --first-id 12 --last-id 20 > captions/new-range.srt)
```

Do not redirect to an existing or source file. A failed command may leave an empty new destination due to shell redirection.

Supported strict input: UTF-8 with optional leading BOM, LF or CRLF normalized to LF, unique numeric cue IDs preserved as literal strings, exact HH:MM:SS,mmm timing with a single spaced arrow, positive cue intervals and nondecreasing starts, overlapping cues allowed. Raw cue payload lines (including style markup) are preserved exactly, apart from newline representation. Empty/whitespace-only malformed payloads and unsupported timing settings are rejected.

Do not renumber, rebase timestamps, extend/trim or rewrite cue text. The selected output retains the original timeline. If a different clip requires time rebasing, use separately explicit timing authorization and verify that transformation independently. Reparse generated SRT and compare ordered selected cues before stdout. Structural verification is not proof of caption accuracy, actual playback, language or audio sync.

Input max 2 MiB, 5,000 cues, 200 lines and 10,000 characters per cue; explicit inclusive range size ≤5,000. Python stdlib only, no media, network, installation, source writes or publication. Exit 0 exact selected range; 2 invalid/missing/unsupported/unsafe input, no SRT bytes emitted.
