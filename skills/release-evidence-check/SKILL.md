---
name: release-evidence-check
description: Check a local release evidence manifest for separate asset rights records, QA checks, destination authorization, and observed-publication claims before reporting a release.
---

# Release Evidence Check

Use this offline, read-only Python 3.9+ tool when a release report must
distinguish evidence of rights, technical QA, authorization and public state.

```sh
python scripts/check.py release.json
```

The manifest uses neutral opaque IDs, SHA-256 digests, dates (YYYY-MM-DD),
and record references. Keep the actual correspondence, contracts, credentials,
account identifiers and personal data out of this file. References are labels
for evidence stored separately, not links that this script opens.

Example fictional draft (dummy digest is illustrative):

```json
{
  "version": 1,
  "release_id": "demo-01",
  "asset_ids": ["art-01"],
  "artifact_sha256": "0000000000000000000000000000000000000000000000000000000000000000",
  "rights": [{"asset_id":"art-01","basis":"original","state":"reviewed",
    "evidence_ref":"rights-01","reviewed_on":"2030-01-01"}],
  "qa": {"state":"pass","artifact_sha256":"0000000000000000000000000000000000000000000000000000000000000000",
    "evidence_ref":"qa-01","reviewed_on":"2030-01-01"},
  "destination": {"account_ref":"account-01","destination_ref":"destination-01"},
  "authorization": {"state":"approved","account_ref":"account-01",
    "destination_ref":"destination-01","artifact_sha256":"0000000000000000000000000000000000000000000000000000000000000000",
    "evidence_ref":"approval-01","reviewed_on":"2030-01-01"},
  "publication": {"state":"not_claimed"}
}
```

Rights basis must be original, licensed, permission, or public_domain.
Rights state is reviewed/pending/rejected. QA state is pass/pending/fail.
Authorization state is approved/pending/denied. For pending/rejected records,
evidence references and review dates may be omitted but outstanding review is
flagged. A reviewed/pass/approved record needs a reference and date. QA and
authorization must identify the exact artifact hash. Destination references must
match authorization.

Publication state is not_claimed, submitted or observed_public. Submitted
requires matching destination, artifact hash, evidence reference and date
(`observed_on`); observed_public additionally needs an opaque `public_ref`.
These states are **declared**, not verified remotely. Check the actual live
destination and platform approval separately before telling anyone a release
is public. Never upload based on this manifest alone.

The report returns structural issues and independent evidence gaps. A clean
report only means that supplied fields are internally consistent. It does not
establish rights ownership, license compliance, real QA, genuine approval,
actual file bytes, or live publication. Review the underlying records yourself.
No files are modified. Exit 0: no structural issues or evidence gaps, exit 1:
review gaps or contradictory evidence, exit 2: invalid input.

Limits: one local regular JSON file up to 128 KiB, 100 assets, strict schema,
no symlinks or parent traversal; no network, external tools or package
installation. Reports contain issue codes and asset positions, not input
values or references. Use a trusted stable workspace.
