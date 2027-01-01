---
name: rolling-publish-window-review
description: Review an explicit confirmed-publication ledger against a rolling 24-hour cap and a local calendar-day cap for one account. Calculate conservative ledger capacity offline, without scheduling, posting, or promising platform quota.
---

# Review publishing windows

Confirm the exact platform/account and the caps the user actually authorizes. A local calendar-day limit is not a rolling 24-hour limit. Both can apply. Ledger counts do not establish a platform's actual quota: failed uploads, private drafts, restrictions, account approval and platform-specific accounting may differ. Respect any such block regardless of this report.

Use only public-confirmed publication records for the designated account, with stable IDs, verified publication timestamps and explicit timezone offsets. Obtain the complete ledger for the whole relevant interval, including posts made by someone else. Account ID must be the same stable pseudonym on every record, not merely a display name. If the ledger completeness is unknown, timestamps are uncertain, records conflict, or an upload is unresolved, stop and verify instead of assuming available slots.

Run the local, stdlib-only calculator with an explicitly authorized JSON snapshot:

```sh
python scripts/review.py < approved_ledger.json
```

```json
{
  "account": "platform-demo-account",
  "now": "2027-02-02T10:00:00+00:00",
  "timezone": "Europe/London",
  "rolling_cap": 10,
  "calendar_cap": 8,
  "coverage_start": "2027-02-01T09:59:00+00:00",
  "coverage_end": "2027-02-02T10:00:00+00:00",
  "complete": true,
  "records": [
    {"account":"platform-demo-account","id":"post-a","published_at":"2027-02-02T08:00:00+00:00","status":"confirmed"}
  ]
}
```

Use exact ISO 8601 timestamp strings with seconds and explicit offset or Z. Specify an installed IANA zone (or UTC); missing zone data is a blocker, never silently replace it. Supply actual caps as integers (0 is permitted); both are mandatory. Coverage means the interval was verified, not that the oldest post coincidentally falls within it. Set complete false if anything is missing; coverage must extend from at least the earlier of local midnight or 24 hours ago to the supplied current time. No future-dated records are accepted.

The helper allows 1 MiB input and 5,000 records, deduplicates only identical ID/account/instant confirmations, rejects mixed accounts and conflicting IDs, and reports null available capacity for incomplete coverage or unresolved status. A confirmed post exactly 24 hours old is counted conservatively; local day is determined by timezone conversion. The available ledger capacity is the smaller of each cap minus its count, floored at zero. It is never authorization to publish. Reconfirm live platform rules, pending uploads and any approval before an external step. Re-run with a fresh complete snapshot just before any authorized publication; a stale snapshot is not a reservation.
