---
name: shot-timeline-continuity-review
description: Review an offline shot-plan timeline for exact coverage, gaps and overlaps, declared event duplication, shot-length guidance, optional hint events and an explicit final CTA hold or skip policy.
---

# Shot Timeline Continuity Review

Use this Python 3.9+ offline tool to check an explicit planned edit before
rendering, or to audit a manually recorded edit decision list. It checks
declared fields, not actual pixels, audio, story quality, or video edits.

```sh
python scripts/review.py timeline.json
```

Example fictional 12-second design:

```json
{
  "version": 1,
  "duration_ms": 12000,
  "require_two_hints": true,
  "cta": {"policy":"hold","min_hold_ms":3000},
  "shots": [
    {"shot_id":"s1","event_id":"setup","kind":"opening","start_ms":0,"end_ms":3000},
    {"shot_id":"s2","event_id":"clue-one","kind":"hint","start_ms":3000,"end_ms":6000},
    {"shot_id":"s3","event_id":"clue-two","kind":"hint","start_ms":6000,"end_ms":9000},
    {"shot_id":"s4","event_id":"end-card","kind":"cta","start_ms":9000,"end_ms":12000}
  ]
}
```

## Interpretation

- Time uses integer milliseconds and half-open shot intervals [start,end).
  Input order is editorial order. A shot must start where the previous one
  ends, beginning at zero and ending at declared total duration.
- Shot IDs and event IDs must be distinct opaque labels. Duplicate event IDs
  are a review flag: verify whether a genuinely new visual development is
  intended rather than renaming repeats. Valid kinds are opening, action,
  hint, reveal, reflection and cta. This does not judge meaning or visual
  originality.
- Default shot-length guidance is 3–5 seconds. Override by adding optional
  `"guidance":{"min_ms":2000,"max_ms":6000}`. A hold shot with kind cta
  is exempt from general pacing guidance but must meet its own explicit
  duration requirement.
- With require_two_hints true, at least two distinct hint event IDs are
  needed; two labels alone do not establish meaningful new clues.
- CTA must explicitly be `{"policy":"skip"}` (no CTA shots) or
  `{"policy":"hold","min_hold_ms":3000}` (exactly one CTA, last shot,
  enough planned time). Do not infer that every video needs a call to action.
  Review the actual ending with the recorded audio and platform safe area.
- Report uses input positions and codes; it does not print shot/event IDs.
  Exit 0: plan structure and requested requirements are consistent; duration
  guidance warnings can remain. Exit 1: structural error or requested
  continuity/hint/CTA requirement unmet. Exit 2: invalid input.

Final delivery still requires watching the rendered video, confirming real
movement and information progression, audio continuity, visual readability,
rights, and any publication permission. This script never renders, edits,
opens media, or contacts external services.

Bounds: one local JSON regular file up to 256 KiB, 1,000 shots, times up to
3 hours, no symlinks/hard links/parent traversal. Use trusted stable workspace.
