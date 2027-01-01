---
name: api-reverse-engineer
description: Infer an offline API contract from explicitly authorized, sanitized request and response shape summaries, identify divergent behavior and missing observations, and produce a route inventory without connecting to or probing any service.
---

# API Reverse Engineer

Use to understand an API that the owner controls or has explicit permission to examine in a test environment. Obtain sanitized structural observations from the owner-approved test workflow first. Do not intercept another person's traffic, bypass authorization, extract credentials, replay requests, enumerate a live host, or probe any service. This helper neither captures traffic nor connects to an API.

Create a neutral JSON ledger with route **templates**, methods, observed status codes, and field names/types only. Never include account identifiers, URLs, personal data, request or response values, headers, cookies, tokens, or raw request captures. Replace dynamic path segments with approved placeholders such as `{item_id}`; keep the route and field names generic when possible. Do not use confidential route names in a public report.

```json
{
  "version": 1,
  "scope": "owned_test",
  "observations": [
    {"route":"/items/{item_id}","method":"GET","status":200,
     "request_fields":{},"response_fields":{"title":"string","quantity":"integer"}},
    {"route":"/items/{item_id}","method":"GET","status":404,
     "request_fields":{},"response_fields":{"message":"string"}}
  ]
}
```

```sh
python scripts/infer.py < approved_shape_ledger.json
```

Allowed scopes: owned_test or permissioned_test; approved methods GET, HEAD, POST, PUT, PATCH, DELETE, OPTIONS; status 100–599. Each field map contains only names and type labels (string, integer, number, boolean, object, array, null). Empty maps mean no fields were captured; do not treat omission as proof of an absent field. For each route/method it lists observed status counts and per-status field types with presence counts. Multiple types or missing observations warrant review; the report never infers authentication, mandatory parameters, error semantics, or a supported production contract.

Bounded offline input: at most 256 KiB, 500 observations, 40 fields per map; strict schema. Values, sensitive-looking fields, URL/query strings, and numeric literal path segments are rejected. Exit 0 means the supplied structure was parsed, not that the service or its security is verified. Exit 2 means invalid input. Compare with official API documentation or an authorized test harness before any integration. Never publish private routes or artifacts.
