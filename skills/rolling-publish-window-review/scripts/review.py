"""Conservative offline publication ledger review. Reads stdin, writes stdout only."""
import datetime as dt
import json
import re
import sys
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

MAX_INPUT = 1_048_576
MAX_RECORDS = 5000
TOP = {"account", "now", "timezone", "rolling_cap", "calendar_cap",
       "coverage_start", "coverage_end", "complete", "records"}
RECORD = {"account", "id", "published_at", "status"}
UTC = dt.timezone.utc


def unique_keys(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("duplicate key")
        result[key] = value
    return result


def exact(obj, fields):
    if not isinstance(obj, dict) or set(obj) != fields:
        raise ValueError("missing or extra field")


def token(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", value):
        raise ValueError("invalid opaque identifier")
    return value


def instant(value):
    if not isinstance(value, str) or not re.fullmatch(
        r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?(?:Z|[+-]\d\d:\d\d)", value
    ):
        raise ValueError("explicit timezone and seconds required")
    if not value.endswith("Z") and (int(value[-5:-3]) > 23 or int(value[-2:]) > 59):
        raise ValueError("invalid offset")
    parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    if value.endswith("-00:00"):
        raise ValueError("unknown offset")
    result = parsed.astimezone(UTC)
    if not 1971 <= result.year <= 2099:
        raise ValueError("unsupported timestamp year")
    return result


def cap(value):
    if type(value) is not int or not 0 <= value <= MAX_RECORDS:
        raise ValueError("invalid cap")
    return value


def zone(value):
    if not isinstance(value, str) or len(value) > 80 or not (
        value == "UTC" or re.fullmatch(r"[A-Za-z0-9_+-]+(?:/[A-Za-z0-9_+-]+)+", value)
    ):
        raise ValueError("explicit IANA zone required")
    if value.startswith(("posix/", "right/")):
        raise ValueError("unsupported timezone variant")
    try:
        return ZoneInfo(value)
    except ZoneInfoNotFoundError:
        raise ValueError("timezone unavailable") from None


def evaluate(data):
    exact(data, TOP)
    account = token(data["account"])
    now = instant(data["now"])
    tz = zone(data["timezone"])
    rolling_cap, calendar_cap = cap(data["rolling_cap"]), cap(data["calendar_cap"])
    start, end = instant(data["coverage_start"]), instant(data["coverage_end"])
    if start > end or end > now:
        raise ValueError("invalid coverage interval")
    if type(data["complete"]) is not bool:
        raise ValueError("completeness must be boolean")
    rows = data["records"]
    if not isinstance(rows, list) or len(rows) > MAX_RECORDS:
        raise ValueError("record count exceeds limit")

    rolling_start = now - dt.timedelta(hours=24)
    local_date = now.astimezone(tz).date()
    midnight = dt.datetime.combine(local_date, dt.time.min)
    # Earliest UTC interpretation protects coverage at ambiguous or skipped midnight.
    local_start = min(midnight.replace(tzinfo=tz, fold=fold).astimezone(UTC)
                      for fold in (0, 1))
    required_start = min(rolling_start, local_start)
    holds = []
    if not data["complete"]:
        holds.append("ledger_not_complete")
    if start > required_start or end != now:
        holds.append("coverage_does_not_span_required_window")
    seen = {}
    duplicates = 0
    for row in rows:
        exact(row, RECORD)
        if token(row["account"]) != account:
            raise ValueError("mixed accounts")
        ident = token(row["id"])
        status = row["status"]
        if status not in ("confirmed", "unknown", "pending"):
            raise ValueError("invalid status")
        when = instant(row["published_at"])
        if when > now:
            raise ValueError("future publication")
        if when > end and status == "confirmed":
            raise ValueError("confirmation outside ledger coverage end")
        key = (status, when)
        if ident in seen:
            if seen[ident] != key:
                raise ValueError("conflicting duplicate ID")
            duplicates += 1
            continue
        seen[ident] = key
        if status != "confirmed" and "unresolved_publication" not in holds:
            holds.append("unresolved_publication")
    times = [t for status, t in seen.values() if status == "confirmed"]
    rolling = sum(rolling_start <= t <= now for t in times)
    calendar = sum(t.astimezone(tz).date() == local_date for t in times)
    rolling_available = max(0, rolling_cap - rolling)
    calendar_available = max(0, calendar_cap - calendar)
    return {
        "account": account,
        "as_of_utc": now.isoformat(),
        "timezone": data["timezone"],
        "local_date": local_date.isoformat(),
        "rolling_start_inclusive_utc": rolling_start.isoformat(),
        "required_coverage_start_utc": required_start.isoformat(),
        "complete_verified_interval_claim": not holds,
        "hold_reasons": holds,
        "identical_duplicates_ignored": duplicates,
        "observed_confirmed_rolling": rolling,
        "observed_confirmed_calendar": calendar,
        "rolling_cap": rolling_cap,
        "calendar_cap": calendar_cap,
        "rolling_ledger_capacity": None if holds else rolling_available,
        "calendar_ledger_capacity": None if holds else calendar_available,
        "available_ledger_capacity": None if holds else min(rolling_available, calendar_available),
        "platform_capacity_verified": False,
        "publication_authorized": False,
    }


def parse(raw):
    if len(raw) > MAX_INPUT:
        raise ValueError("input too large")
    try:
        return evaluate(json.loads(raw, object_pairs_hook=unique_keys))
    except (RecursionError, OverflowError):
        raise ValueError("invalid input") from None


def main():
    try:
        report = parse(sys.stdin.buffer.read(MAX_INPUT + 1))
    except (ValueError, UnicodeError):
        print("Invalid ledger; verify account, schema, timestamps, IDs, zone and coverage.", file=sys.stderr)
        print(json.dumps({"available_ledger_capacity": None, "publication_authorized": False}))
        return 2
    print(json.dumps(report, indent=2, allow_nan=False))
    return 3 if report["hold_reasons"] else 0


if __name__ == "__main__":
    sys.exit(main())
