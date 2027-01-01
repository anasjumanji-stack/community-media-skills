---
name: render-queue-verifier
description: Verify a local render queue manifest and checkpoint ledger for distinct outputs, integrity, reported delivery metadata, duplicate publication claims, and safe resume candidates without publishing or modifying media.
---

# Render Queue Verifier

Use before resuming a batch or reporting its local completion. Requires Python
3.9+ on a POSIX system with directory-relative opens and no-follow support.
Run the script with a local workspace root and its relative manifest filename:

```sh
python scripts/verify.py ./render-workspace queue.json
```

The manifest must be a UTF-8 JSON object with version 1 and an array of jobs.
Example (the dummy hash is illustrative, not evidence):

```json
{
  "version": 1,
  "jobs": [
    {"id":"shot-01","output":"renders/shot-01.mp4","state":"pending"},
    {"id":"shot-02","output":"renders/shot-02.mp4","state":"completed",
     "sha256":"0000000000000000000000000000000000000000000000000000000000000000",
     "expected":{"width":720,"height":1280,"fps":24,"duration_ms":4000},
     "reported":{"width":720,"height":1280,"fps":24,"duration_ms":4000},
     "publication":{"state":"none"}}
  ]
}
```

## Verification and resumption

- Each job has a unique ID and unique relative output. Supported states:
  pending, failed, completed. Completed requires a valid SHA-256 and an
  existing nonempty regular output with that exact hash. Identical completed
  output content is flagged rather than counted as distinct.
- Optional expected metadata must match supplied reported dimensions, FPS
  and duration in integer milliseconds (FPS and duration use exact equality).
  These are manifest assertions, not independently decoded metadata; run a
  separate media preflight and manual review for measured values.
- Optional publication has state none or claimed. A claim requires a unique
  opaque reference, locally verified completion and distinct output content.
  References are checked for duplicate claims only. It is never proof of
  remote publication; verify the actual destination separately. Claims are
  not published by this script.
- The JSON output contains sanitized job IDs, verification status, issue codes
  and resume labels. Resume candidates are pending/failed jobs with absent
  output and no publication claim. Existing output, conflicting identity,
  invalid records, missing hash, or any queue integrity issue are held for
  review. Never overwrite existing outputs or re-publish based on this report.
- Exit 0: manifest and applicable local checkpoints are consistent (not all
  necessarily complete). Exit 1: a queue issue warrants review. Exit 2:
  invalid or unsupported input. The tool does not create checkpoints, render,
  alter files, decode media, connect to services, or authorize publication.

Bounds: 256 KiB manifest, 200 jobs, 512 MiB per completed output and 1 GiB
total hash budget. Only explicit relative paths with conservative filename
characters are accepted. Symlinks, hard-linked files, special files and
parent traversal are rejected. Output names, references and hashes are not
printed; IDs must be neutral opaque labels, not private information. The
workspace must be trusted and stable while running. This is not a file sandbox
against a process modifying the workspace concurrently.
