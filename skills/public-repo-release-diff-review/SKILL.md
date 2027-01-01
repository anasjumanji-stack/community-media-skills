---
name: public-repo-release-diff-review
description: Compare explicit baseline and candidate text-file manifests against declared additions, modifications and removals before public repository release. Offline hash-and-size scope review, not secret scanning or publication approval.
---

# Review an intended public repository diff

Use two freshly collected, explicitly authorized manifests for the exact release scope: the current baseline and candidate, with relative POSIX paths, SHA-256 of file bytes and byte sizes. Verify these describe the exact target and proposed revision separately. Do not collect arbitrary home, account, configuration or hidden files. This checker reads no repository or files: its output relies entirely on the supplied manifests.

Declare expected changes with exact old/new hashes and sizes before checking. A removal must be explicitly declared; a changed hash or size that differs from the authorized expectation is unexpected. Paths allowed by the checker are only a narrow generic text-source/docs set, not a claim that their contents are safe. Hidden paths, potentially private/config paths, unknown extensions, archives and media are rejected; the only generic hidden names accepted are root-level .gitignore and .gitattributes. The exact root-only public index skills_catalog.json is additionally permitted; other JSON (including nested copies or config JSON) remains excluded. Never bypass path exclusions to get a green result.

Run offline (stdlib only):

```sh
python scripts/review.py < approved_release_manifests.json
```

```json
{
  "baseline":[],
  "candidate":[{"path":"docs/guide.md","sha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","size":123}],
  "expected_changes":[{"path":"docs/guide.md","before":null,"after":{"sha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","size":123}}]
}
```

Hashes in this synthetic example are illustrative, not actual file hashes. Baseline and candidate must be complete for the explicitly approved release scope. Expected change values use null for an absent file; do not use null for an unknown hash. Compare adds, modifications, removals and no-op expectations. Reject duplicate paths and case collisions; no shell, filesystem access, scanning or network.

A clear manifest comparison means actual reported changes exactly match the declared changes. It does **not** prove file bytes, ownership, source provenance, absence of credentials/private content, license compliance, completeness, actual branch state, or permission to publish. Review the actual diff and perform the independently required secrets/privacy/license and tests checks before a release. Keep publication/merge approval separate; the tool never modifies or publishes.

Input is bounded to 1 MiB, 2,000 entries per list, plain relative paths at most 240 characters and files up to 16 MiB. Exit status 2 is invalid input; 3 is mismatched or missing expected changes; 0 is exact manifest match only.
