---
name: public-release-partitioned-review
description: Apply the collection's conservative public release guard to every regular text file in an explicitly approved staged public tree when it exceeds the guard's 500-file per-review limit. Partition without weakening any check and verify complete coverage and stability.
---

# Exhaustive partitioned public release review

Use only in a verified checkout of this collection when an authorized text-only public staging tree exceeds the sibling guard's per-invocation file cap. This is an exhaustive partition, not a way to skip findings.

```sh
python scripts/review.py /authorized/staging --batch-size 250
```

List every real path, refuse symlinks, hidden/cache entries except root .gitignore, unsupported files, overlarge files, >5,000 files or >100 MiB total. Copy stable file bytes with original relative paths into bounded temporary batches; call the collection's unchanged sibling public-release-check scanner on each. Verify complete disjoint coverage and a second full manifest identical to the first, and fail if any batch flags or cannot run. Temporary data is private and removed when done. No repository or source writes, publication, credentials, external network or claim that automated scanning can prove all secrets absent. Manually review the exact public diff and permissions separately. A failed or incomplete review never authorizes a retry with weaker checks.
