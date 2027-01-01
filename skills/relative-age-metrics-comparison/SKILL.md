---
name: relative-age-metrics-comparison
description: Compare social posts at matched time since publication using shares per 100 views, watch time and skip rate from explicit offline analytics snapshots. Preserve missing metrics and avoid attributing causes from observational data.
---

# Compare posts at comparable ages

Use only authorized snapshots from the same platform, account, observation scope, and metric definitions. Check the source labels and timestamps; never infer a missing field from another metric. Use pseudonymous IDs, not account credentials or personal details.

Choose one age tolerance and one matched-pair rule **before** looking at performance. Pair one baseline post with one candidate post of similar published age, comparable format, and measurement scope. Match without using outcomes; document excluded posts, unmatched counts, and the matching rule separately. Do not reuse posts or compare different measurement windows (for example lifetime versus first-day counts). Age matching does not control audience, promotion, topic, duration or seasonality.

Run the stdlib-only helper:

```sh
python scripts/compare.py < approved_metrics.json
```

Supply exactly:
```json
{"age_tolerance_seconds":3600,"pairs":[{"baseline":{"id":"old-1","age_seconds":86400,"views":200,"shares":4,"watch_seconds":12.5,"skip_percent":null},"candidate":{"id":"new-1","age_seconds":87000,"views":400,"shares":6,"watch_seconds":13,"skip_percent":32}}]}
```

Age is elapsed seconds between publishing and observation. Views and shares are observed counts, watch_seconds is **average watch seconds**, skip_percent is a percentage from 0 to 100, not a fraction. All four metrics are required fields but may be null when genuinely unavailable. Do not encode unavailable observations as 0. If the platform measures a different metric, leave that field null. Confirm common semantics before using the example schema.

The helper reads at most 1 MiB from stdin, accepts 1–200 explicitly selected pairs, validates unique IDs, ages, and bounded values, and flags/excludes age mismatches. It outputs JSON with per-pair differences (candidate minus baseline), paired equal-weight mean deltas and sample counts. Shares per 100 views = 100 × shares/views; zero or missing views and missing shares make the rate unavailable. Observed zero shares with positive views gives zero. Aggregate rates are deliberately not pooled across posts with different exposure. Watch and skip means use only pairs where both observations exist. Percentage-point skip changes are absolute, not relative percentage changes.

Treat outputs as a descriptive comparison of these pairs, not causal evidence or guaranteed reach. Report missing fields, excluded pairs, small samples, raw view counts, and the single proposed follow-up test (one change, comparable age and scope). Do not turn a measured difference into an explanation without a controlled test. The helper does not fetch analytics, write files, publish, or access accounts.
