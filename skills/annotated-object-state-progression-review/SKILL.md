---
name: annotated-object-state-progression-review
description: Compare ordered human-reviewed object state checkpoints, flag repeated or mismatched states and incomplete identity evidence without relying on pixel movement or camera travel.
---
# Review annotated visual state progression

Use an approved ordered list of visibly distinct states of one identified object, such as closed, partially open, open, plus independently reviewed observations from actual frames of one continuous shot. The expected object ID must refer to the same subject throughout. Adjacent expected states must differ. Labels and confidence are supplied by a reviewer, not inferred from images. No amount of pixel movement or camera travel alone establishes a state transition.

Missing, uncertain, unavailable, or unconfirmed object identity, state or frame/time evidence yields UNKNOWN. Wrong confirmed states are MISMATCH; adjacent confirmed observations of the same state when a transition is required yield REPEATED_STATE_EVIDENCE. All supplied frame and time values must increase strictly in planned checkpoint order, regardless of observation order. Do not silently discard inconvenient observations or reuse one frame.

Input JSON contains object_id, checkpoints (ordered id and state_id), and observations (checkpoint_id, object_id, state_id, frame, time_ms, confidence). Confidence is confirmed, uncertain, or unavailable. Missing observations may be omitted; unavailable observations require null evidence fields. Incomplete evidence is not approval. Two to 100 checkpoints, at most 128 KiB input, nonnegative integer frame and time. Example:

```json
{"object_id":"lid","checkpoints":[{"id":"start","state_id":"closed"},{"id":"end","state_id":"open"}],"observations":[{"checkpoint_id":"start","object_id":"lid","state_id":"closed","frame":0,"time_ms":0,"confidence":"confirmed"}]}
```

```sh
python scripts/review.py < observations.json
python -B -m unittest discover -s scripts -v
```

Exit 0 all supplied checkpoint requirements matched, 1 mismatch or unresolved, 2 malformed. This compares review evidence; it is not automatic event detection, proof of continuous action, actual identity, visual quality, medical or publication approval. Inspect playback and rights separately. Standard library only; no media reads, network, writes, or publication.
