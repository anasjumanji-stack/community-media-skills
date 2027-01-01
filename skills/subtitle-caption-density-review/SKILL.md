---
name: subtitle-caption-density-review
description: Measure union caption-occupied time and rapid cue-onset runs within declared video segments from numeric cue intervals. Offline design density review, not reading rate, timing accuracy or visual quality certification.
---

# Review caption density per segment

Use to compare how much of an authorized planned video segment is occupied by captions and whether cue onsets change rapidly. This differs from character/word reading rate: it measures timeline occupancy and onset spacing, with no text or media. Define segments and thresholds before analyzing results; busy dialogue may legitimately have higher occupancy.

```sh
python scripts/review.py < approved_density_manifest.json
```

```json
{"duration_ms":10000,
 "segments":[{"index":1,"start_ms":0,"end_ms":5000},{"index":2,"start_ms":5000,"end_ms":10000}],
 "cues":[{"index":1,"start_ms":500,"end_ms":2000},{"index":2,"start_ms":1800,"end_ms":3500},
         {"index":3,"start_ms":4800,"end_ms":6000}],
 "max_occupied_fraction":0.75,"rapid_onset_gap_ms":1500,"minimum_rapid_run_cues":3}
```

Integer ms, half-open intervals. Segments are one-based, ordered and nonoverlapping; gaps between segments are intentionally outside the review. Cues are one-based ordered by nondecreasing start time and may overlap. The tool clips cues to each segment and calculates union occupied milliseconds: overlapping intervals count once, touching ones join, and a straddling cue contributes only its overlap to each segment. Fraction = union occupied ms / segment duration ms. Flag only fractions strictly above the user-selected limit.

Rapid activity is a consecutive sequence of cue **starts within the same segment** whose neighboring start gaps are at or below rapid_onset_gap_ms (threshold inclusive). A run is flagged if at least minimum_rapid_run_cues starts occur; a cue that started outside the segment can occupy time but not create an onset inside it. Equal starts can be flagged as rapid. These figures are descriptive editorial proxies, not claims about font readability, spoken word accuracy, audio sync, subtitle load on screen, causality or artistic merit.

Use one planned caption track. Review actual shots, layout, text and dialogue before any edit; never retime or suppress legitimate cues to meet an arbitrary threshold. Bounded stdin JSON (1 MiB, 400 segments, 2,000 cues) and stdout only; no media reads, network, writes or publication. Exit 3 if review flags exist, 2 malformed input, 0 no declared flags.
