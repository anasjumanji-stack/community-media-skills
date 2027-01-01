"""Offline, deterministic linear-light palette swatches and contrast estimates."""
import json
import math
import re
import sys

MAX_INPUT = 16_384
FIELDS = {"base", "accent", "sky", "caption", "sky_mix", "shadow_strength",
          "highlight_strength", "minimum_caption_contrast"}


def unique_keys(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("duplicate key")
        result[key] = value
    return result


def finite_range(value, low, high):
    if type(value) not in (int, float) or not low <= value <= high or not math.isfinite(value):
        raise ValueError("invalid bounded number")
    return float(value)


def channel_to_linear(channel):
    return channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4


def channel_to_srgb(channel):
    channel = max(0.0, min(1.0, channel))
    return 12.92 * channel if channel <= 0.0031308 else 1.055 * channel ** (1 / 2.4) - 0.055


def decode(value):
    if not isinstance(value, str) or not re.fullmatch(r"#[0-9A-Fa-f]{6}", value):
        raise ValueError("invalid sRGB hex")
    return tuple(channel_to_linear(int(value[i:i+2], 16) / 255) for i in (1, 3, 5))


def encode(linear):
    return "#" + "".join(f"{round(255 * channel_to_srgb(ch)):02X}" for ch in linear)


def blend(a, b, amount):
    return tuple(x * (1 - amount) + y * amount for x, y in zip(a, b))


def luminance(linear):
    return sum(c * k for c, k in zip(linear, (0.2126, 0.7152, 0.0722)))


def swatch(mid, shadow, highlight):
    return {
        "shadow": encode(blend(mid, (0, 0, 0), shadow)),
        "midtone": encode(mid),
        "highlight": encode(blend(mid, (1, 1, 1), highlight)),
    }


def contrast(a, b):
    light, dark = sorted((luminance(decode(a)), luminance(decode(b))), reverse=True)
    return (light + 0.05) / (dark + 0.05)


def evaluate(data):
    if not isinstance(data, dict) or set(data) != FIELDS:
        raise ValueError("unexpected or missing field")
    base, accent, sky = (decode(data[name]) for name in ("base", "accent", "sky"))
    caption = data["caption"]
    if caption is not None:
        caption = encode(decode(caption))
    sky_mix, shadow, high = (finite_range(data[key], 0, 1) for key in
                              ("sky_mix", "shadow_strength", "highlight_strength"))
    minimum = finite_range(data["minimum_caption_contrast"], 1, 21)
    mid = blend(base, sky, sky_mix)
    accent_mid = blend(accent, sky, sky_mix)
    ambient = blend(sky, base, sky_mix)
    palettes = {"base": swatch(mid, shadow, high),
                "accent": swatch(accent_mid, shadow, high)}
    colors = [(f"{family}.{level}", value) for family, levels in palettes.items()
              for level, value in levels.items()]
    colors.append(("ambient", encode(ambient)))
    colors.append(("sky_reference", encode(sky)))
    estimates = [] if caption is None else [
        {"swatch": label, "background": value, "ratio": contrast(caption, value),
         "meets_selected_threshold": contrast(caption, value) >= minimum}
        for label, value in colors
    ]
    return {"base": palettes["base"], "accent": palettes["accent"], "ambient": encode(ambient),
            "sky_reference": encode(sky), "caption": caption,
            "relative_luminance": {name: luminance(decode(value)) for name, value in colors},
            "minimum_caption_contrast": minimum, "caption_uniform_swatch_estimates": estimates,
            "actual_footage_reviewed": False, "caption_readability_certified": False,
            "aesthetic_quality_certified": False}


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
        print("Invalid palette input; use exact sRGB hex values and bounded strengths.", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
