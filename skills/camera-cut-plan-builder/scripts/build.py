"""Build a mathematical perspective camera framing draft."""
import argparse
from itertools import product
import json
import math
import os
from pathlib import Path
import stat
import sys

MAX_BYTES = 128 * 1024
MAX_SHOTS = 200
MAX_COORD = 10000
MIN_EXTENT = .001
OCCUPANCY = {"wide": .55, "medium": .75, "detail": .90}


class InputError(ValueError):
    pass


def read_local(name):
    path = Path(name)
    if path.suffix.lower() != ".json" or ".." in path.parts:
        raise InputError("invalid_path")
    if os.name != "posix" or not all(hasattr(os, key) for key in
                                     ("O_DIRECTORY", "O_NOFOLLOW", "O_NONBLOCK")):
        raise InputError("unsupported_platform")
    absolute = Path(os.path.abspath(path))
    current = os.open("/", os.O_RDONLY | os.O_DIRECTORY)
    try:
        for part in absolute.parts[1:-1]:
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                            dir_fd=current)
            os.close(current)
            current = child
        fd = os.open(absolute.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                     dir_fd=current)
        with os.fdopen(fd, "rb") as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise InputError("not_single_regular_file")
            if info.st_size > MAX_BYTES:
                raise InputError("file_too_large")
            data = stream.read(MAX_BYTES + 1)
    finally:
        os.close(current)
    if len(data) > MAX_BYTES:
        raise InputError("file_too_large")
    try:
        def unique(pairs):
            result = {}
            for key, value in pairs:
                if key in result:
                    raise InputError("duplicate_key")
                result[key] = value
            return result
        return json.loads(data.decode("utf-8"), object_pairs_hook=unique)
    except (ValueError, UnicodeError, RecursionError):
        raise InputError("invalid_json") from None


def keys(value, expected):
    return isinstance(value, dict) and set(value) == set(expected)


def finite(value, minimum, maximum):
    return type(value) in (int, float) and minimum <= value <= maximum


def vector(value, minimum, maximum):
    return isinstance(value, list) and len(value) == 3 and all(
        finite(x, minimum, maximum) for x in value)


def dot(a, b):
    return sum(x*y for x, y in zip(a, b))


def plan_shot(shot, aspect, vfov, inclination, safe):
    if (not keys(shot, {"shot_type", "subject", "half_extents", "azimuth_deg"}) or
            not isinstance(shot["shot_type"], str) or shot["shot_type"] not in OCCUPANCY or
            not vector(shot["subject"], -MAX_COORD, MAX_COORD) or
            not vector(shot["half_extents"], MIN_EXTENT, MAX_COORD) or
            not finite(shot["azimuth_deg"], -360, 360)):
        raise InputError("invalid_shot")
    angle = math.radians(shot["azimuth_deg"])
    incl = math.radians(inclination)
    horizontal = (math.cos(angle), math.sin(angle), 0.0)
    outward = (horizontal[0]*math.cos(incl), horizontal[1]*math.cos(incl), math.sin(incl))
    right = (-math.sin(angle), math.cos(angle), 0.0)
    up = (-horizontal[0]*math.sin(incl), -horizontal[1]*math.sin(incl), math.cos(incl))
    ytan = math.tan(math.radians(vfov) / 2)
    xtan = aspect * ytan
    occupancy = OCCUPANCY[shot["shot_type"]]
    # Normalized image spans [-1,1] from center to frame edges.
    limit_x = 2 * min(.5-safe["left"], safe["right"]-.5) * occupancy
    limit_y = 2 * min(.5-safe["bottom"], safe["top"]-.5) * occupancy
    corners = [tuple(sign*extent for sign, extent in zip(signs, shot["half_extents"]))
               for signs in product((-1, 1), repeat=3)]
    projections = [(dot(corner, right), dot(corner, up), dot(corner, outward))
                   for corner in corners]
    # depth of each corner = distance - displacement toward the camera.
    # Each corner imposes independent horizontal, vertical and positive depth bounds.
    dist = max(z + max(abs(x)/(xtan*limit_x), abs(y)/(ytan*limit_y), 1e-6)
               for x, y, z in projections)
    dist += max(1e-6, abs(dist)*1e-9)
    rect_x = [.5 + .5*x/(xtan*(dist-z)) for x, _, z in projections]
    rect_y = [.5 + .5*y/(ytan*(dist-z)) for _, y, z in projections]
    target = shot["subject"]
    return {
        "shot_type": shot["shot_type"],
        "camera_position": [center + dist*axis for center, axis in zip(target, outward)],
        "look_at": target, "up": list(up), "distance": dist,
        "projected_box": {"left": min(rect_x), "right": max(rect_x),
                          "bottom": min(rect_y), "top": max(rect_y)},
        "occupancy_upper_fraction_of_centered_safe_frame": occupancy,
    }


def build(doc):
    if (not keys(doc, {"version", "aspect_ratio", "vertical_fov_deg", "inclination_deg", "safe_frame", "shots"}) or
            type(doc["version"]) is not int or doc["version"] != 1 or
            not finite(doc["aspect_ratio"], .2, 5) or
            not finite(doc["vertical_fov_deg"], 10, 120) or
            not finite(doc["inclination_deg"], -80, 80) or
            not isinstance(doc["shots"], list) or not 1 <= len(doc["shots"]) <= MAX_SHOTS):
        raise InputError("invalid_manifest")
    safe = doc["safe_frame"]
    if (not keys(safe, {"left", "right", "bottom", "top"}) or
            not all(finite(x, 0, 1) for x in safe.values()) or
            safe["left"] > .49 or safe["right"] < .51 or
            safe["bottom"] > .49 or safe["top"] < .51):
        raise InputError("invalid_safe_frame")
    drafts = [plan_shot(shot, doc["aspect_ratio"], doc["vertical_fov_deg"],
                        doc["inclination_deg"], safe) for shot in doc["shots"]]
    return {"draft_shots": drafts, "aspect_ratio": doc["aspect_ratio"],
            "vertical_fov_deg": doc["vertical_fov_deg"],
            "inclination_deg": doc["inclination_deg"], "safe_frame": safe,
            "rendered_framing_verified": False, "collision_check_performed": False,
            "manual_review_required": True}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest")
    args = parser.parse_args(argv)
    try:
        result = build(read_local(args.manifest))
    except (InputError, OSError, OverflowError):
        print(json.dumps({"input_error": "invalid_or_unreadable_manifest"}))
        return 2
    print(json.dumps(result, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
