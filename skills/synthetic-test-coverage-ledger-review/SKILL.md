---
name: synthetic-test-coverage-ledger-review
description: Review explicit requirement-to-synthetic-test traceability, positive and negative case expectations, declared test outcomes, evidence labels and run IDs. Offline ledger review only; does not execute tests or certify software.
---

# Review synthetic test coverage evidence

Use when a project has explicit scope and you need to check whether the claimed synthetic test results trace to each requirement. Define requirements and required case kinds before seeing outcomes; choose negative cases for rejection/error/safety behavior when relevant. Use only opaque IDs and neutral evidence labels, not real customer records, logs, paths, credentials, or test contents.

Run the stdlib-only numeric/status manifest checker:

```sh
python scripts/review.py < approved_test_ledger.json
```

```json
{
  "expected_run_id":"run-demo-2",
  "requirements":[{"id":"req-a","required_cases":["positive","negative"]}],
  "tests":[
    {"id":"test-1","requirement_ids":["req-a"],"case_kind":"positive","status":"pass","run_id":"run-demo-2","evidence_label":"fixture-1"},
    {"id":"test-2","requirement_ids":["req-a"],"case_kind":"negative","status":"not_run","run_id":null,"evidence_label":null}
  ]
}
```

A positive case exercises behavior that should succeed; a negative case exercises expected rejection or failure modes. A test of expected rejection passes when the assertion succeeds; it is not recorded as fail merely because it deliberately exercises invalid input. Every requirement must declare one or both case kinds. Multiple requirements may map to a test only when its actual assertions genuinely exercise all of them. The checker cannot confirm this.

All pass/fail claims require explicit run IDs and evidence labels; null or mismatched run IDs and missing evidence are flagged, not accepted as current coverage. Record not_run explicitly; never manufacture pass evidence. A label is a reference to reviewed evidence, not proof that the evidence exists. The tool distinguishes missing traceability, missing required case kinds, linked failures/stale/unrun/missing evidence and requirements with a declared current evidenced pass for each required case. An additional linked failing or unresolved test is not erased by another pass.

The helper reads bounded JSON (1 MiB, 500 requirements, 2000 tests, 100 requirement links/test), emits stdout only. No real tests are run; it does not inspect code, coverage instrumentation or evidence files, and cannot certify implementation, environment, code-path coverage, quality or security. Review the actual assertions and evidence shown, run authorized tests separately, and report the observed results rather than extrapolating. No uploads or external steps.
