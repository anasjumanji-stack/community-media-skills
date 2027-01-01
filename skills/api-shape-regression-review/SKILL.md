---
name: api-shape-regression-review
description: Compare two authorized sanitized local API response-shape inventories for route, status, field type-set and observed missingness changes without sending API requests.
---

# API Shape Regression Review

Use Python 3.9+ and two local sanitized JSON inventories of an API you are
authorized to inspect. This is a retrospective shape comparison, not
endpoint discovery, live probing, credential handling, or a security scanner.

```sh
python scripts/compare.py baseline.json candidate.json
cat candidate.json | python scripts/compare.py baseline.json -
```

Example fictional inventory:

```json
{
  "version": 1,
  "endpoints": [
    {"route":"/v1/widgets/{widget_id}","method":"GET","responses":[
      {"status":200,"fields":[
        {"path":"widget.count","types":["integer"],"observed_missing":false},
        {"path":"widget.label","types":["string","null"],"observed_missing":null}
      ]}
    ]}
  ]
}
```

Supply only route **templates** (never concrete IDs), uppercase HTTP methods,
integer response status codes (100–599), neutral schema field paths, sets
of observed JSON types, and observed-missing flags. Use true when at least one
observation missed that field; false when all observations contained it; null
when not measured. A type of null and an absent key are distinct. Types
are null, boolean, integer, number, string, array, object. If comparing
representations that distinguish integer from number, use that convention
consistently. A synthetic or empty field list is permitted for non-object
responses; the inventory does not infer top-level body types.

- Compare route template and method as a key, response statuses within each
  endpoint, then exact field paths within each common status.
- Report added and removed endpoints, statuses and fields, expanded or narrowed
  type sets, and false-to-true missingness as new observed missingness. Unknown
  flags remain separate; a change from unknown to present/absent is not evidence
  of a regression. Different route syntax is treated as a different route.
- Findings are observations, not guaranteed breaking changes. Sample coverage,
  API contracts, optional fields, compatibility policy, and consumer tests
  matter. Confirm against a trusted schema and authorized integration tests.
  Never make a deployment decision based only on this script.
- No raw bodies, header values, query strings, hostnames, concrete user IDs,
  cookies, tokens, passwords or other private data are needed. Use only
  deliberately sanitized manifests. The report prints input positions and
  change codes, not routes, paths or field values. Type names are reported
  from the fixed enum.
- Exit 0: successfully compared, no differences or unknown transitions.
  Exit 1: review findings (additions are not necessarily regressions).
  Exit 2: invalid or unsupported input.

Limits: 256 KiB per inventory, 250 route/method combinations, 40 statuses per
endpoint, 200 fields per response, 5,000 total fields per inventory. One
input may be stdin. Local files must be regular JSON files without hard links,
symlinks or parent traversal. Standard library only, no network, writes,
packages or external commands. Use a trusted stable workspace.
