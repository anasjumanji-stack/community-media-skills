---
name: verse-range-overlap-review
description: Audit a local ledger of numbered passage intervals and paired question/answer roles for cross-pair range overlaps, missing partners, duplicate roles, mismatched partner ranges and unresolved passage references before producing new educational media.
---

# Verse Range Overlap Review

Use this read-only Python 3.9+ tool on a ledger of declared chapter and verse
intervals. It is a general numerical overlap screen, not a religious-text
validator. It does not contain scripture, record audio, transcribe speech,
or determine whether two questions repeat the same underlying idea.

```sh
python scripts/review.py ledger.json
```

Example fictional numbered-passage ledger:

```json
{
  "version": 1,
  "records": [
    {"pair_id":"pair-01","role":"question","range":{"chapter":2,"first":5,"last":7}},
    {"pair_id":"pair-01","role":"answer","range":{"chapter":2,"first":5,"last":7}},
    {"pair_id":"pair-02","role":"question","range":{"chapter":2,"first":7,"last":9}},
    {"pair_id":"pair-02","role":"answer","range":null}
  ]
}
```

- Intervals are inclusive. Same chapter and shared numbered verse = overlap.
  A question and answer from the same pair may overlap by design; the tool
  counts these separately from independent-pair overlaps. Any cross-pair
  overlap is a review flag, not proof of a duplicate question or prohibition.
- If a complete pair has two resolved but unequal chapter/first/last values,
  flag its partner range mismatch separately. This is a review flag for
  workflows expecting exact passage pairing. It is not a cross-pair overlap
  or evidence of what was actually recited. Unresolved partners retain their
  separate unresolved flag rather than being called a mismatch.
- Every pair should have exactly one question and one answer. A missing
  role, repeated role, malformed range, and unresolved `null` range are
  reported distinctly. Do not silently treat unknown ranges as new material.
- The report uses 1-based input positions, not pair IDs, and gives full overlap
  counts plus at most 200 examples for each overlap category. An example is a
  record-to-record overlap, not a unique content or publication count.
- Human review must verify actual chapter/verse numbering against the intended
  source, the selected source audio and its permitted use, question meaning,
  past publication records, and the final artifact. Shared verses can support
  distinct concepts; disjoint ranges can still ask a repeated question.
  This script cannot establish originality or the passage actually spoken.

Exit 0 means no structural, unresolved, partner-mismatch, or independent-overlap review flags.
Exit 1 means there are flags to review. Exit 2 means invalid input. The tool
does not modify files, use network services, or publish.

Bounds: one local regular JSON file up to 256 KiB; at most 1,000 records,
positive integer chapter and verse numbers up to 100,000, neutral opaque IDs.
The number bound is a resource constraint, not a canon-specific verse limit.
POSIX no-follow opens reject symlinks, hard links, parent traversal and
nonregular files. Use a trusted stable workspace; no real passage text/audio
or account data is needed.
