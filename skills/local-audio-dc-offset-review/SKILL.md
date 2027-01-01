---
name: local-audio-dc-offset-review
description: Inspect bounded moving-window signed PCM sample means, exact positive and negative digital-rail contributions, and local DC bias that a whole-file average can hide. Use for one explicitly authorized local WAV, without clipping diagnosis, DC filtering or other repairs.
---

# Local audio DC offset review

Use on the explicitly authorized WAV actually intended for review. Choose the maximum absolute signed sample mean as a fraction of full scale, a maximum exact digital-rail sample fraction and a nonoverlapping window. The focus is local mean bias over time and the effect of exact rail samples, distinct from aggregate peak/loudness review.

```sh
python scripts/review.py --root ./authorized-audio --wave final.wav \
  --window-ms 1000 --max-abs-mean-fs 0.01 --max-exact-rail-fraction 0.001
```

Example thresholds are not a universal engineering standard. Each channel produces these findings per window and for the whole file:

- Signed sample mean normalized to full scale (DC mean) and absolute threshold flag.
- Counts at exactly the positive and negative digital rails, fraction of all frames, count asymmetry, and signed rail-code contribution to whole-window mean. PCM rails are asymmetric (for signed 16-bit, +32767 and −32768); unsigned 8-bit is centered at 128.
- The mean normalized to full scale of the non-rail samples and the difference from the full window mean. If every sample is at a rail, non-rail mean is null. This is a descriptive comparison, not an estimate of what a signal would have been without clipping.
- Channels with a local mean flag but no whole-file DC flag. Opposite or diluted bias can be hidden by long averages; compare actual window locations. The report does not claim the cause.

Flags use strict greater-than comparisons and the last partial window is preserved. Mean bias alone does not prove a hardware fault, audibility, manipulation or DC coupling; finite windows containing ordinary low-frequency/asymmetric waveform portions may have a nonzero mean. Exact rail hits do not prove or exclude upstream clipping or intersample peaks. This tool does not filter, trim, center, normalize, de-clip, resample, repair, edit or publish audio.

Exit 0 = completed with no declared flags; exit 1 = a local or aggregate threshold flag; exit 2 = invalid/unavailable. JSON stdout only. Safe POSIX no-follow regular-file opens under an explicit authorized root; 128 MiB, 600 seconds, 32 million interleaved samples, 2400 windows, 1–8 channels, 8–96 kHz, unsigned 8-bit or signed little-endian 16/24/32-bit uncompressed PCM. Window 250–10000 ms, mean fraction threshold 0..0.5, exact rail fraction threshold 0..1. Standard library only; no network, installs or writes.
