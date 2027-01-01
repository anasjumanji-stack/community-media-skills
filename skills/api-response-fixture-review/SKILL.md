---
name: api-response-fixture-review
description: Validate explicit synthetic API response fixture shape observations against a supplied local field-type and requiredness contract, including response status and unknown-field handling, without live requests.
---

# API Response Fixture Review

Use this offline Python 3.9+ checker on synthetic response shape fixtures and
a simple local contract you are authorized to test. Unlike an inventory
comparison, each fixture is evaluated against explicit expectations.

```sh
python scripts/check.py fixtures.json
```

Example fictional manifest:

```json
{
  "version": 1,
  "unknown_fields": "reject",
  "expectations": [
    {"status":200,"fields":[
      {"path":"item.count","required":true,"types":["integer"]},
      {"path":"item.label","required":false,"types":["string","null"]}
    ]}
  ],
  "fixtures": [
    {"id":"sample-01","status":200,"fields":[
      {"path":"item.count","type":"integer"}
    ]}
  ]
}
```

Supply neutral schema paths and declared type observations only. Do not add
real request/response values, accounts, credentials, headers, cookies,
hostnames, tokens, API URLs, or private data. Allowed types are null, boolean,
integer, number, string, array and object. The observation for a fixture field
can also be unknown, which means unverified; it is not the JSON null type.
Integer and number are distinct labels unless both are explicitly allowed.

- Status codes must be integer HTTP codes 100–599. Every fixture status
  must be declared in expectations. A declared status without a fixture is a
  coverage gap, not a passing observation.
- Each status has a set of flattened schema paths. Required fields must appear
  in each fixture of that status; optional fields may be absent. Listed
  field types must match the allowed set. An unknown type is a review gap.
- Set unknown_fields to reject or allow explicitly. Reject flags unexpected
  paths; allow records a separate informational finding without failure.
- The report prints fixture and field positions and fixed issue codes only.
  No field or fixture IDs, input values, or paths are echoed. Findings check
  the supplied shape observations, not live data, schemas, semantic values,
  API behavior, network security, nested JSON Schema, or complete test coverage.
- Exit 0: supplied fixtures match and every expected status is covered (allowed
  unknown-field notices may remain). Exit 1: mismatch or review gap. Exit 2:
  invalid file. Review additional boundary/semantic tests and authorized
  integration results before making release decisions.

Limits: one local JSON regular file up to 256 KiB, 40 expected statuses,
250 fixtures, 200 fields each and 5,000 total field records. No symlinks,
hard links, parent traversal, network calls, downloads, package installation
or mutations. Intended for a trusted stable POSIX workspace.
