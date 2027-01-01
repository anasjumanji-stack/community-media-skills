---
name: dependency-license-manifest-review
description: Review explicit dependency license evidence manifests for missing, stale, unknown or restricted declarations and documentation. Offline triage only; does not infer legal permissions, fetch licenses or redistribute dependencies.
---

# Dependency license evidence review

Use when preparing an existing project for possible distribution or commercial use. Supply only a curated manifest of dependencies explicitly authorized for this review. Identify the exact versions and distinguish source code, model weights, fonts, media and other assets. Check the original project's documented license and any separate terms applicable to the exact version or artifact. A repository license does not automatically cover every file or asset.

Run the local stdlib checker:

```sh
python scripts/review.py < approved_dependency_manifest.json
```

```json
{
  "as_of_date":"2027-02-01",
  "max_evidence_age_days":180,
  "dependencies":[
    {"name":"example-library","version":"1.0","artifact":"source",
     "declared_spdx":"MIT","source_url":"https://example.org/project",
     "evidence_date":"2027-01-15","commercial_use":"yes",
     "license_documentation":"available","attribution":"required"}
  ]
}
```

Every field is required; use null for missing declared_spdx, source_url or evidence_date, rather than a guess. The declared SPDX field records an identifier or expression exactly as sourced, not machine-verified SPDX syntax. Record commercial_use as yes, no or unknown based on actual reviewed terms. Record license_documentation as available, missing or unknown; attribution as required, not-required, unknown, or missing (e.g. required but the attribution notice cannot be located). A public HTTPS project link must contain no credentials, query, fragment, local/private address, or personal identifiers. Use stable public canonical source links; the helper will not open or verify them.

The checker flags unknown/missing/restricted declarations and stale declared evidence as review items, with no automatic license interpretation. Required attribution means follow up with actual notice obligations, not that attribution is inherently restrictive. Even an unflagged record remains unverified by the tool. Do not say a project is legally approved, compatible, or commercially permitted based solely on this manifest; check actual terms, changes, licenses of bundled assets, obligations, and distribution context. Consult qualified legal counsel if necessary.

Use bounded stdin JSON (1 MiB, 1000 rows); exact fields only. No license or artifact download, dependency installation, account access, publishing or redistribution. The checker emits summary and review flags as JSON to stdout; nonzero exit indicates flagged or invalid input.
