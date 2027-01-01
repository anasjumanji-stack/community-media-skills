---
name: local-frame-to-pcm-grid-plan
description: Convert explicitly declared video-frame intervals at a rational constant frame rate into contiguous integer PCM sample-frame slots with one deterministic rounding rule and measured boundary error. Use for planning sample-accurate narration or effects windows before assembling existing authorized audio.
---

# Video frame to PCM sample grid plan

Use after identifying the **actual constant video frame rate as a rational numerator and denominator**, total video frames, desired PCM sample rate, and declared ordered frame boundaries. This helper plans timestamps only; it does not read, synthesize, stretch, trim, mix or export media.

```json
{"fps_num":30000,"fps_den":1001,"sample_rate":48000,"boundaries":[0,29,59,90]}
```

```sh
python scripts/plan.py < frame-boundaries.json
```

Each video boundary maps to its ideal rational PCM sample-frame coordinate, then **rounds to nearest sample; exact halves round upward**. Adjacent intervals share the same converted endpoint rather than separately rounding durations. Thus the output slots tile the declared duration with no overlaps or accumulating rounding drift, each boundary error at most half a PCM sample. Start is inclusive, end exclusive. The report includes signed rational error per boundary and an exact maximum absolute error. Sample-frame coordinates refer to both channels at a time, not interleaved individual samples.

Input is bounded UTF-8 JSON from stdin only: exactly the four fields, 1–240 fps (rational), positive denominator/numerator up to 100000, 8–192 kHz, 2–1001 strictly increasing integer boundaries beginning at zero, maximum 2-hour clip. A nonvalid declaration is rejected rather than guessed. Use output before placing approved clips; each actual clip must still fit its declared slot and match sample format. Do not use for variable frame rate, arbitrary timestamp sequences, dropped frame repair, content synchronization, inferred speech offsets, or a claim that a final video is aligned. Validate final decoded media separately.

```sh
python -B -m unittest discover -s scripts -p test_plan.py -v
```
