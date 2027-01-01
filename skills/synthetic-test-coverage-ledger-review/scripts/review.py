"""Offline traceability ledger review; no test execution or evidence file access."""
import json
import re
import sys

MAX_INPUT = 1_048_576
MAX_REQUIREMENTS = 500
MAX_TESTS = 2000
MAX_LINKS = 100
KINDS = ("positive", "negative")


def unique_keys(entries):
    result = {}
    for key, value in entries:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def exact(obj, keys):
    if not isinstance(obj, dict) or set(obj) != keys:
        raise ValueError("missing or unexpected fields")


def token(value, nullable=False):
    if nullable and value is None:
        return None
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", value):
        raise ValueError("invalid opaque identifier")
    return value


def enum(value, options):
    if not isinstance(value, str) or value not in options:
        raise ValueError("invalid enum")
    return value


def evaluate(doc):
    exact(doc, {"expected_run_id", "requirements", "tests"})
    expected_run = token(doc["expected_run_id"])
    requirements = doc["requirements"]
    tests = doc["tests"]
    if not isinstance(requirements, list) or not 1 <= len(requirements) <= MAX_REQUIREMENTS:
        raise ValueError("invalid requirements count")
    if not isinstance(tests, list) or len(tests) > MAX_TESTS:
        raise ValueError("invalid tests count")

    required = {}
    links = {}
    for row in requirements:
        exact(row, {"id", "required_cases"})
        ident = token(row["id"])
        cases = row["required_cases"]
        if not isinstance(cases, list) or not 1 <= len(cases) <= len(KINDS):
            raise ValueError("invalid required case list")
        selected = [enum(case, KINDS) for case in cases]
        if len(selected) != len(set(selected)) or ident in required:
            raise ValueError("duplicate requirement or required case")
        required[ident] = selected
        links[ident] = []

    reviewed = []
    seen = set()
    for row in tests:
        exact(row, {"id", "requirement_ids", "case_kind", "status", "run_id", "evidence_label"})
        ident = token(row["id"])
        if ident in seen:
            raise ValueError("duplicate test ID")
        seen.add(ident)
        case = enum(row["case_kind"], KINDS)
        status = enum(row["status"], ("pass", "fail", "not_run"))
        run = token(row["run_id"], nullable=True)
        label = token(row["evidence_label"], nullable=True)
        requirement_ids = row["requirement_ids"]
        if not isinstance(requirement_ids, list) or len(requirement_ids) > MAX_LINKS:
            raise ValueError("invalid requirement links")
        checked = [token(link) for link in requirement_ids]
        if len(set(checked)) != len(checked) or any(link not in required for link in checked):
            raise ValueError("duplicate or unknown requirement link")
        flags = []
        if not checked:
            flags.append("test_has_no_requirement")
        if status == "not_run":
            flags.append("not_run")
            if run is not None or label is not None:
                flags.append("unrun_test_has_declared_evidence")
        else:
            if status == "fail":
                flags.append("declared_failure")
            if run is None:
                flags.append("missing_run_id")
            elif run != expected_run:
                flags.append("run_id_mismatch")
            if label is None:
                flags.append("missing_evidence_label")
        result = dict(row, flags=flags, declared_current_evidenced_pass=(status == "pass" and not flags))
        reviewed.append(result)
        for link in checked:
            links[link].append(result)

    results = []
    for ident, cases in required.items():
        linked = links[ident]
        missing_cases = [case for case in cases if not any(r["case_kind"] == case for r in linked)]
        unpassed_cases = [case for case in cases if not any(r["case_kind"] == case and
                            r["declared_current_evidenced_pass"] for r in linked)]
        unresolved = [r["id"] for r in linked if r["flags"]]
        results.append({
            "id": ident, "required_cases": cases, "linked_test_ids": [r["id"] for r in linked],
            "missing_traceability": not linked, "missing_required_cases": missing_cases,
            "required_cases_without_current_evidenced_pass": unpassed_cases,
            "linked_flagged_test_ids": unresolved,
            "declared_requirements_evidence_complete": not unpassed_cases and not unresolved,
        })
    complete_count = sum(r["declared_requirements_evidence_complete"] for r in results)
    flagged_tests = sum(bool(t["flags"]) for t in reviewed)
    return {"requirement_count": len(results), "test_count": len(reviewed),
            "declared_complete_requirements": complete_count, "flagged_test_count": flagged_tests,
            "ledger_review_clear": complete_count == len(results) and not flagged_tests,
            "requirements": results, "tests": reviewed, "actual_tests_executed": False,
            "evidence_verified": False, "quality_certified": False}


def parse(raw):
    if len(raw) > MAX_INPUT:
        raise ValueError("input exceeds limit")
    try:
        return evaluate(json.loads(raw, object_pairs_hook=unique_keys))
    except (RecursionError, OverflowError):
        raise ValueError("invalid input") from None


def main():
    try:
        report = parse(sys.stdin.buffer.read(MAX_INPUT + 1))
    except (ValueError, UnicodeError):
        print("Invalid synthetic test ledger; verify IDs, schema, case kinds and limits.", file=sys.stderr)
        return 2
    print(json.dumps(report, allow_nan=False, indent=2))
    return 0 if report["ledger_review_clear"] else 3


if __name__ == "__main__":
    sys.exit(main())
