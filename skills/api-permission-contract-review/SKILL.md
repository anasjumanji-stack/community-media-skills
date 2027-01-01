---
name: api-permission-contract-review
description: Review an authorized local API permission design contract and synthetic allow/deny scenario matrix for missing cases and contradictory declared decisions without live API probing.
---

# API Permission Contract Review

Use Python 3.9+ to review a design for a service you own or are authorized
to inspect. This tool compares a deliberately simple all-of permission
contract with synthetic declared scenarios. It does not exercise actual
authorization enforcement, authenticate, probe endpoints or bypass controls.

```sh
python scripts/review.py permission-design.json
cat permission-design.json | python scripts/review.py -
```

Example fictional design:

```json
{
  "version": 1,
  "routes": [
    {"route":"/v1/widgets/{widget_id}","method":"GET",
     "authentication_required":true,"permissions":["widget.read"]}
  ],
  "scenarios": [
    {"route":"/v1/widgets/{widget_id}","method":"GET",
     "authenticated":true,"granted":["widget.read"],"decision":"allow"},
    {"route":"/v1/widgets/{widget_id}","method":"GET",
     "authenticated":true,"granted":[],"decision":"deny"},
    {"route":"/v1/widgets/{widget_id}","method":"GET",
     "authenticated":false,"granted":[],"decision":"deny"}
  ]
}
```

## Contract and review rules

- A route/method must be unique. Supply templates with placeholders instead
  of actual identifiers. Permissions are neutral, opaque scope labels,
  not credentials. This version supports all-of permissions: authenticated
  callers must have every required permission. A public route explicitly
  declares authentication_required false and an empty permission list.
- Each synthetic scenario gives a declared decision (allow or deny) and
  synthetic granted-scope labels. Anonymous scenarios must have no grants.
  Compare the declared decision to the stated contract.
- Coverage for every authenticated route requires an authenticated allow,
  an anonymous deny, and one authenticated scenario missing exactly each
  required permission while holding all other required permissions, with
  decision deny. Public routes require an anonymous allow. A route with no
  required permissions but authentication still required needs authenticated
  allow and anonymous deny. These cases are minimal design coverage, not
  complete policy/security tests.
- Unknown route/method, duplicate scenario, mismatch, or missing expected
  coverage is a review flag. Reports use input positions and fixed codes,
  not route names, permission strings or grants.
- Do not treat a clean report as verified security or actual behavior.
  Resource ownership, tenancy, roles, contextual policy, request semantics,
  deny precedence and real enforcement paths demand separate approved
  integration tests. This tool does not model those mechanisms.

No hostnames, live IDs, headers, request bodies, credentials, passwords,
cookies, tokens, private information or external service access are needed.
Exit 0 means design and scenarios are internally consistent with minimum
coverage. Exit 1 means review flags. Exit 2 means invalid input.
Limits: 256 KiB input, 250 routes, 2,000 scenarios, at most 32 permissions per
record. Accept an explicit local JSON regular file or stdin. POSIX file opens
reject symlinks, hard links, parent traversal and special files. No writes,
network, package installs or other code execution. Use a trusted workspace.
