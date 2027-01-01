import unittest
from review import evaluate, parse, MAX_INPUT

def row(ident="a", when="2027-02-02T08:00:00+00:00", account="demo", status="confirmed"):
    return dict(account=account, id=ident, published_at=when, status=status)

def ledger(records=None, **kwargs):
    d = dict(account="demo", now="2027-02-02T10:00:00Z", timezone="UTC",
             rolling_cap=10, calendar_cap=8, coverage_start="2027-02-01T09:00:00Z",
             coverage_end="2027-02-02T10:00:00Z", complete=True,
             records=[row()] if records is None else records)
    d.update(kwargs)
    return d

class ReviewTests(unittest.TestCase):
    def test_basic(self):
        r = evaluate(ledger())
        self.assertEqual(r["available_ledger_capacity"], 7)
        self.assertFalse(r["platform_capacity_verified"])
        self.assertFalse(r["publication_authorized"])

    def test_two_windows_and_inclusive_boundary(self):
        r = evaluate(ledger([row("a", "2027-02-01T10:00:00Z"),
                             row("b", "2027-02-01T09:59:59Z"),
                             row("c"), row("d", "2027-02-02T10:00:00Z")],
                            rolling_cap=3, calendar_cap=8))
        self.assertEqual(r["observed_confirmed_rolling"], 3)
        self.assertEqual(r["observed_confirmed_calendar"], 2)
        self.assertEqual(r["available_ledger_capacity"], 0)

    def test_offset_dedup(self):
        r = evaluate(ledger([row(), row(when="2027-02-02T03:00:00-05:00")]))
        self.assertEqual(r["identical_duplicates_ignored"], 1)
        self.assertEqual(r["observed_confirmed_rolling"], 1)

    def test_conflicting_id(self):
        with self.assertRaises(ValueError):
            evaluate(ledger([row(), row(when="2027-02-02T09:00:00Z")]))

    def test_account_isolation(self):
        with self.assertRaises(ValueError): evaluate(ledger([row(account="other")]))

    def test_false_complete(self):
        r = evaluate(ledger(complete=False))
        self.assertIsNone(r["available_ledger_capacity"])
        self.assertEqual(r["hold_reasons"], ["ledger_not_complete"])

    def test_inadequate_coverage(self):
        for updates in ({"coverage_start": "2027-02-01T10:00:01Z"},
                        {"coverage_end": "2027-02-02T09:59:59Z"}):
            self.assertIsNone(evaluate(ledger(**updates))["available_ledger_capacity"])

    def test_unresolved_status(self):
        for status in ("unknown", "pending"):
            self.assertIsNone(evaluate(ledger([row(status=status)]))["available_ledger_capacity"])

    def test_future_and_unknown_timezone_rejected(self):
        for when in ("2027-02-03T00:00:00Z", "2027-02-02T08:00:00",
                     "2027-02-02T08:00:00-00:00", "2027-02-02",
                     "2027-02-02T08:00:00+00:99"):
            with self.assertRaises(ValueError): evaluate(ledger([row(when=when)]))

    def test_invalid_caps(self):
        for value in (None, -1, True, 5001):
            with self.assertRaises(ValueError): evaluate(ledger(calendar_cap=value))

    def test_zero_cap_and_empty_ledger(self):
        self.assertEqual(evaluate(ledger([], rolling_cap=0))["available_ledger_capacity"], 0)
        self.assertEqual(evaluate(ledger([]))["available_ledger_capacity"], 8)

    def test_dst_25_hour_calendar_day(self):
        # NYC local 23:30 on fall-back day; midnight is 24.5 hours earlier.
        d = ledger([row(when="2026-11-01T04:15:00Z")],
            timezone="America/New_York", now="2026-11-02T04:30:00Z",
            coverage_start="2026-11-01T04:00:00Z", coverage_end="2026-11-02T04:30:00Z")
        r = evaluate(d)
        self.assertEqual(r["observed_confirmed_calendar"], 1)
        self.assertEqual(r["observed_confirmed_rolling"], 0)
        d["coverage_start"] = "2026-11-01T04:30:00Z"
        self.assertIsNone(evaluate(d)["available_ledger_capacity"])

    def test_dst_spring(self):
        d = ledger([row(when="2026-03-08T04:45:00Z")],
            timezone="America/New_York", now="2026-03-09T03:30:00Z",
            coverage_start="2026-03-08T03:30:00Z", coverage_end="2026-03-09T03:30:00Z")
        r = evaluate(d)
        self.assertEqual(r["observed_confirmed_calendar"], 0)
        self.assertEqual(r["observed_confirmed_rolling"], 1)

    def test_unknown_zone_and_traversal(self):
        for tz in ("invalid/zone", "../etc/passwd", "localtime"):
            with self.assertRaises(ValueError): evaluate(ledger(timezone=tz))

    def test_duplicate_json_keys(self):
        with self.assertRaises(ValueError): parse(b'{"account":"one","account":"two"}')

    def test_input_caps(self):
        with self.assertRaises(ValueError): parse(b" " * (MAX_INPUT + 1))
        with self.assertRaises(ValueError): evaluate(ledger([row()] * 5001))

    def test_confirmed_after_coverage(self):
        with self.assertRaises(ValueError):
            evaluate(ledger(coverage_end="2027-02-02T07:59:59Z"))

if __name__ == "__main__":
    unittest.main()
