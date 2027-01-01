"""Offline declarative video profile calculation; no conversion or file access."""
import fractions
import json
import sys

MAX_INPUT = 16_384
SOURCE = {"width", "height", "fps_num", "fps_den", "duration_ms"}
TARGET = {"width", "height", "fps_num", "fps_den", "video_codec", "audio_codec", "container",
          "video_kbps", "audio_kbps", "audio_sample_rate"}


def unique_keys(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def exact(obj, keys):
    if not isinstance(obj, dict) or set(obj) != keys:
        raise ValueError("unexpected or missing fields")


def integer(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError("integer outside allowed bounds")
    return value


def dims(obj, even=False):
    w, h = (integer(obj[k], 2, 16384) for k in ("width", "height"))
    if w * h > 64_000_000 or even and (w % 2 or h % 2):
        raise ValueError("invalid or oversized dimensions")
    return w, h


def fps(obj):
    numerator = integer(obj["fps_num"], 1, 1_000_000)
    denominator = integer(obj["fps_den"], 1, 100100)
    rate = fractions.Fraction(numerator, denominator)
    if not 1 <= rate <= 240:
        raise ValueError("unsupported frame rate")
    return rate


def even_floor(value):
    return (value.numerator // value.denominator // 2) * 2


def centered_edges(total, content):
    remainder = total - content
    leading = remainder // 2
    return leading, remainder - leading


def evaluate(data):
    exact(data, {"source", "target", "geometry", "approved_crop"})
    src, target = data["source"], data["target"]
    exact(src, SOURCE)
    exact(target, TARGET)
    sw, sh = dims(src)
    tw, th = dims(target, even=True)
    source_fps, target_fps = fps(src), fps(target)
    duration = integer(src["duration_ms"], 1, 24 * 60 * 60 * 1000)
    video_rate = integer(target["video_kbps"], 50, 200000)
    audio_rate = integer(target["audio_kbps"], 16, 512)
    if type(target["audio_sample_rate"]) is not int or target["audio_sample_rate"] not in (32000, 44100, 48000):
        raise ValueError("unsupported audio sample rate")
    if (target["video_codec"], target["audio_codec"], target["container"]) != ("h264", "aac", "mp4"):
        raise ValueError("unsupported codec/container profile")
    mode = data["geometry"]
    if mode not in ("fit", "crop") or type(data["approved_crop"]) is not bool:
        raise ValueError("invalid geometry or approval")
    if mode == "crop" and not data["approved_crop"]:
        raise ValueError("crop requires explicit approval")

    src_aspect, dst_aspect = fractions.Fraction(sw, sh), fractions.Fraction(tw, th)
    warnings = []
    if mode == "fit":
        scale = min(fractions.Fraction(tw, sw), fractions.Fraction(th, sh))
        cw, ch = even_floor(sw * scale), even_floor(sh * scale)
        if min(cw, ch) < 2:
            raise ValueError("aspect fit cannot produce valid even dimensions")
        left, right = centered_edges(tw, cw)
        top, bottom = centered_edges(th, ch)
        geometry = {"content_width": cw, "content_height": ch,
                    "padding": dict(left=left, right=right, top=top, bottom=bottom),
                    "source_crop": None, "source_area_removed_fraction": 0.0}
        effective_aspect = fractions.Fraction(cw, ch)
        reference_aspect = src_aspect
        if scale > 1:
            warnings.append("upscaling_requested")
    else:
        # Use exact target aspect ratio in even dimensions, when possible.
        gcd = dst_aspect
        # Each axis must be a multiple of reduced ratio times two.
        unit_w, unit_h = 2 * gcd.numerator, 2 * gcd.denominator
        multiples = min(sw // unit_w, sh // unit_h)
        if multiples < 1:
            raise ValueError("exact even source center crop not possible")
        cw, ch = multiples * unit_w, multiples * unit_h
        left, right = centered_edges(sw, cw)
        top, bottom = centered_edges(sh, ch)
        geometry = {"content_width": tw, "content_height": th,
                    "padding": dict(left=0, right=0, top=0, bottom=0),
                    "source_crop": dict(x=left, y=top, width=cw, height=ch,
                                        removed_left=left, removed_right=right,
                                        removed_top=top, removed_bottom=bottom),
                    "source_area_removed_fraction": 1 - cw * ch / (sw * sh)}
        effective_aspect = fractions.Fraction(cw, ch)
        reference_aspect = dst_aspect
        if tw > cw or th > ch:
            warnings.append("upscaling_requested")
        if cw * ch < sw * sh:
            warnings.append("verify_center_crop_visually")
    distortion = abs(float(effective_aspect / reference_aspect) - 1)
    if distortion > 0.01:
        raise ValueError("even-pixel fit would distort aspect by more than one percent")
    if distortion:
        warnings.append("minor_even_pixel_aspect_rounding")
    if target_fps > source_fps:
        warnings.append("target_fps_exceeds_source_no_new_motion_guarantee")
    elif target_fps < source_fps:
        warnings.append("target_fps_below_source_review_motion")
    # kbps are decimal, duration ms; exact integer ceiling of nominal bytes.
    bits_thousand = (video_rate + audio_rate) * duration
    nominal_bytes = (bits_thousand + 7) // 8
    return {"geometry_mode": mode, "geometry": geometry,
            "output": {**target, "sample_aspect_ratio": "1:1", "duration_ms": duration},
            "source_aspect": f"{src_aspect.numerator}:{src_aspect.denominator}",
            "target_aspect": f"{dst_aspect.numerator}:{dst_aspect.denominator}",
            "aspect_relative_rounding_error": distortion,
            "nominal_payload_bytes": nominal_bytes,
            "estimate_excludes_container_overhead_and_bitrate_variation": True,
            "warnings": warnings, "encoder_executed": False,
            "platform_acceptance_verified": False, "render_quality_verified": False}


def parse(raw):
    if len(raw) > MAX_INPUT:
        raise ValueError("input exceeds limit")
    try:
        return evaluate(json.loads(raw, object_pairs_hook=unique_keys))
    except (RecursionError, OverflowError):
        raise ValueError("invalid input") from None


def main():
    try:
        result = parse(sys.stdin.buffer.read(MAX_INPUT + 1))
    except (ValueError, UnicodeError):
        print("Invalid delivery profile; verify exact fields, geometry, codec values and bounds.", file=sys.stderr)
        return 2
    print(json.dumps(result, allow_nan=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
