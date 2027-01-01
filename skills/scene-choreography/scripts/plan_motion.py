#!/usr/bin/env python3
"""Generate deterministic normalized timing keys for an original scene action."""
import argparse
import json
import math

def smooth(x):
    x = min(1.0, max(0.0, float(x)))
    return x * x * x * (x * (6.0 * x - 15.0) + 10.0)

def build(frames, fps, anticipation=.18, action_end=.80, overshoot=.08):
    if not isinstance(frames, int) or not 12 <= frames <= 2400:
        raise ValueError("frames must be an integer from 12 to 2400")
    if not isinstance(fps, int) or not 12 <= fps <= 60:
        raise ValueError("fps must be an integer from 12 to 60")
    for value in (anticipation, action_end, overshoot):
        if not math.isfinite(value):
            raise ValueError("fractions must be finite")
    if not 0.05 <= anticipation <= 0.40 or not anticipation + 0.25 <= action_end <= 0.95:
        raise ValueError("expected a distinct anticipation, action, and settle")
    if not 0 <= overshoot <= 0.20:
        raise ValueError("overshoot must be between 0 and 0.20")
    a = max(1, round((frames - 1) * anticipation))
    b = min(frames-2, max(a + 1, round((frames - 1) * action_end)))
    output = []
    for f in range(frames):
        if f <= a:
            phase = "anticipate"
            progress = -overshoot * smooth(f/a)
        elif f <= b:
            phase = "act"
            progress = -overshoot + (1 + 2 * overshoot) * smooth((f-a)/(b-a))
        else:
            phase = "settle"
            progress = 1 + overshoot * (1-smooth((f-b)/(frames-1-b)))
        output.append({"frame": f, "time_seconds": round(f/fps, 6),
                       "phase": phase, "progress": round(progress, 8)})
    return {"frames": frames, "fps": fps, "duration_seconds": frames/fps,
            "contact_frame": b, "keys": output,
            "note": "Normalized progress; remap to actual object geometry, ensure contact, and inspect rendered motion."}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--frames",type=int,required=True)
    p.add_argument("--fps",type=int,required=True)
    p.add_argument("--anticipation",type=float,default=.18)
    p.add_argument("--action-end",type=float,default=.80)
    p.add_argument("--overshoot",type=float,default=.08)
    a=p.parse_args()
    try:
        report=build(a.frames,a.fps,a.anticipation,a.action_end,a.overshoot)
    except ValueError as e:
        p.error(str(e))
    print(json.dumps(report,indent=2,allow_nan=False))

if __name__=="__main__":
    main()
