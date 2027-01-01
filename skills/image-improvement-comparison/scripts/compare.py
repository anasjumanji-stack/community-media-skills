#!/usr/bin/env python3
"""Read-only, explicit two-still comparison; no enhancer, model, shell, or network."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import stat
import sys

MAX_BYTES = 64 * 1024 * 1024
MAX_PIXELS = 16_000_000
MAX_ANALYSIS_EDGE = 512
EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}
FORMATS = {"PNG", "JPEG", "WEBP", "BMP", "TIFF"}
PRIVATE_PARTS = {"private", "personal", "secret", "secrets", "credentials", "credential",
                 "password", "passwords", "token", "tokens", "keys", "identity", "identities"}


class Rejected(ValueError):
    pass


def part_ok(part: str) -> None:
    if (not part or part in {".", ".."} or part.startswith(".")
        or part.casefold() in PRIVATE_PARTS or any(c in part for c in "*?[]\\:\x00")
        or any(ord(c) < 32 or ord(c) == 127 for c in part)):
        raise Rejected("unsafe, private or hidden path component")


def image_parts(raw: str) -> tuple[str, ...]:
    if not raw or raw.startswith("/") or Path(raw).is_absolute():
        raise Rejected("use explicit relative still-image paths")
    parts = tuple(raw.split("/"))
    for part in parts:
        part_ok(part)
    if Path(parts[-1]).stem.casefold() in PRIVATE_PARTS or Path(parts[-1]).suffix.casefold() not in EXTENSIONS:
        raise Rejected("unsupported or sensitive filename")
    return parts


def root_fd(raw: str) -> int:
    if (os.name != "posix" or not hasattr(os, "O_NOFOLLOW") or not hasattr(os, "O_DIRECTORY")
        or os.open not in os.supports_dir_fd or os.stat not in os.supports_dir_fd
        or os.stat not in os.supports_follow_symlinks):
        raise Rejected("safe directory-relative no-follow opens unavailable")
    cwd = Path.cwd()
    if cwd in {Path("/"), Path.home()}:
        raise Rejected("run from a specific authorized project directory")
    if not raw or ".." in raw.split("/") or any(ord(c) < 32 or ord(c) == 127 for c in raw):
        raise Rejected("root traversal forbidden")
    p = Path(raw)
    absolute = p if p.is_absolute() else cwd / p
    try:
        absolute.relative_to(cwd)
    except ValueError:
        raise Rejected("root must be inside the current project directory") from None
    fd = os.open("/", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        for part in absolute.parts[1:]:
            part_ok(part)
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = child
        return fd
    except BaseException:
        os.close(fd)
        raise


def open_image_file(anchor: int, parts: tuple[str, ...]) -> int:
    dfd = os.dup(anchor)
    try:
        for part in parts[:-1]:
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=dfd)
            os.close(dfd)
            dfd = child
        prior = os.stat(parts[-1], dir_fd=dfd, follow_symlinks=False)
        if not stat.S_ISREG(prior.st_mode):
            raise Rejected("not an ordinary file; symlinks/special files refused")
        if prior.st_size > MAX_BYTES:
            raise Rejected("file exceeds size cap")
        fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=dfd)
        cur = os.fstat(fd)
        if (not stat.S_ISREG(cur.st_mode) or cur.st_size > MAX_BYTES
            or (prior.st_dev, prior.st_ino) != (cur.st_dev, cur.st_ino)):
            os.close(fd)
            raise Rejected("file changed between validation and open")
        return fd
    finally:
        os.close(dfd)


def identity(st: os.stat_result) -> tuple[int, int, int, int, int]:
    return st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns


def pillow_modules():
    try:
        from PIL import Image
        return Image
    except ImportError:
        return None


def load_still(anchor: int, parts: tuple[str, ...], Image):
    fd = open_image_file(anchor, parts)
    try:
        before = os.fstat(fd)
        with os.fdopen(os.dup(fd), "rb") as source, Image.open(source) as original:
            w, h = original.size
            if w <= 0 or h <= 0 or w * h > MAX_PIXELS:
                raise Rejected("image pixel cap exceeded")
            if getattr(original, "is_animated", False) or getattr(original, "n_frames", 1) != 1:
                raise Rejected("animated or multi-frame input refused")
            if original.format not in FORMATS:
                raise Rejected("unsupported actual image format")
            orientation = original.getexif().get(274, 1)
            # We intentionally do not silently rotate; aligned comparisons need explicit orientation.
            if orientation != 1:
                raise Rejected("EXIF orientation is not upright; normalize copies explicitly before comparison")
            if original.mode not in {"L", "RGB", "RGBA", "LA", "P", "1"}:
                raise Rejected("unsupported image color mode; use explicitly prepared RGB/gray copies")
            has_alpha = "A" in original.getbands() or (original.mode == "P" and "transparency" in original.info)
            if has_alpha:
                alpha = original.convert("RGBA").getchannel("A")
                transparent = alpha.getextrema()[0] != 255
                # Fixed white background for preview proxies only; do not claim aligned
                # pixel comparisons if either image has transparent content.
                white = Image.new("RGBA", original.size, (255, 255, 255, 255))
                rgb = Image.alpha_composite(white, original.convert("RGBA")).convert("RGB")
            else:
                transparent = False
                rgb = original.convert("RGB")
            profile = original.info.get("icc_profile")
            metadata = {"width": w, "height": h, "format": original.format, "mode": original.mode,
                        "icc_profile_sha256": hashlib.sha256(profile).hexdigest() if isinstance(profile, bytes) else None,
                        "transparency_present": transparent, "exif_orientation": orientation,
                        "file_size_bytes": before.st_size}
        if identity(os.fstat(fd)) != identity(before):
            raise Rejected("file changed during image read")
        return rgb, metadata
    finally:
        os.close(fd)


def pix_values(image):
    return list(image.get_flattened_data() if hasattr(image, "get_flattened_data") else image.getdata())


def analysis_image(image, Image):
    w, h = image.size
    edge = max(w, h)
    if edge <= MAX_ANALYSIS_EDGE:
        return image.copy()
    size = (max(1, round(w * MAX_ANALYSIS_EDGE / edge)), max(1, round(h * MAX_ANALYSIS_EDGE / edge)))
    R = getattr(Image, "Resampling", Image)
    return image.resize(size, R.LANCZOS)


def proxies(image, Image) -> dict:
    """Finite-difference gray edges and low-gradient residuals, not quality metrics."""
    thumb = analysis_image(image, Image).convert("L")
    w, h = thumb.size
    vals = pix_values(thumb)
    if w < 3 or h < 3:
        return {"analysis_size": [w, h], "edge_gradient_mean": None, "laplacian_abs_mean": None,
                "flat_residual_mean": None, "flat_pixel_fraction": None}
    gradient = laplacian = residual = flat_count = count = 0
    for y in range(1, h - 1):
        for x in range(1, w - 1):
            i = y * w + x
            c = vals[i]
            l, r, t, b = vals[i - 1], vals[i + 1], vals[i - w], vals[i + w]
            g = (abs(r - l) + abs(b - t)) / 2
            lap = abs(4 * c - l - r - t - b)
            gradient += g
            laplacian += lap
            count += 1
            # A low-gradient central neighborhood can still contain fine texture;
            # this is explicitly a residual proxy, not a noise detector.
            if abs(r - l) <= 4 and abs(b - t) <= 4 and max(l, r, t, b) - min(l, r, t, b) <= 12:
                flat_count += 1
                residual += abs(c - (l + r + t + b) / 4)
    return {"analysis_size": [w, h],
            "edge_gradient_mean": round(gradient / count, 5),
            "laplacian_abs_mean": round(laplacian / count, 5),
            "flat_residual_mean": round(residual / flat_count, 5) if flat_count else None,
            "flat_pixel_fraction": round(flat_count / count, 5)}


def downsample_comparison(before, after, before_meta: dict, after_meta: dict, Image) -> dict:
    bw, bh = before.size
    aw, ah = after.size
    if before_meta["icc_profile_sha256"] != after_meta["icc_profile_sha256"]:
        return {"status": "not_comparable", "reason": "different ICC profiles; no color-managed comparison attempted"}
    if before_meta["transparency_present"] or after_meta["transparency_present"]:
        return {"status": "not_comparable", "reason": "transparent content: composited preview proxies only"}
    # Reject any aspect change beyond integer rounding. No crop/registration/upsampling.
    # Exact ratio or at most half a source pixel of rounding in either dimension.
    if abs(aw * bh - bw * ah) > max(bw, bh) / 2:
        return {"status": "not_comparable", "reason": "different aspect ratio; no crop/stretch attempted"}
    if aw < bw or ah < bh:
        return {"status": "not_comparable", "reason": "candidate smaller than baseline; no upsampling performed"}
    R = getattr(Image, "Resampling", Image)
    candidate = after if after.size == before.size else after.resize(before.size, R.LANCZOS)
    # Compare aligned images at a common bounded inspection size. Candidate first
    # downsampled to true baseline size; both then downsampled identically if large.
    a = analysis_image(before, Image)
    b = candidate if candidate.size == a.size else candidate.resize(a.size, R.LANCZOS)
    va, vb = pix_values(a), pix_values(b)
    abs_sum = sq_sum = 0
    signed = [0, 0, 0]
    n = len(va) * 3
    for p, q in zip(va, vb):
        for j, (x, y) in enumerate(zip(p, q)):
            d = y - x
            abs_sum += abs(d)
            sq_sum += d * d
            signed[j] += d
    mse = sq_sum / n
    return {"status": "compared", "baseline_size": [bw, bh], "bounded_comparison_size": list(a.size),
            "candidate_downsampled_to_baseline": after.size != before.size,
            "mean_absolute_rgb_difference": round(abs_sum / n, 5),
            "rmse_rgb": round(math.sqrt(mse), 5),
            "psnr_db": round(10 * math.log10(255 * 255 / mse), 5) if mse else None,
            "identical_at_comparison_resolution": mse == 0,
            "mean_rgb_shift_after_minus_before": [round(v / len(va), 5) for v in signed],
            "alignment_assumption": "same framing and upright orientation assumed, not visually proven; RGB pixel values only, not a color-managed perceptual assessment"}


def compare(root: str, before_path: str, after_path: str) -> dict:
    p1, p2 = image_parts(before_path), image_parts(after_path)
    if p1 == p2:
        raise Rejected("before and after must be distinct selected paths")
    Image = pillow_modules()
    if Image is None:
        return {"status": "unavailable", "reason": "Pillow not installed; no install attempted"}
    anchor = root_fd(root)
    try:
        try:
            before, bm = load_still(anchor, p1, Image)
            after, am = load_still(anchor, p2, Image)
        except (Image.DecompressionBombError, OSError, ValueError) as exc:
            if isinstance(exc, Rejected):
                raise
            raise Rejected(f"image inaccessible or undecodable: {type(exc).__name__}") from None
    finally:
        os.close(anchor)
    return {"status": "review",
            "before": {"path": before_path, **bm, "proxies": proxies(before, Image)},
            "after": {"path": after_path, **am, "proxies": proxies(after, Image)},
            "actual_dimension_change": {"width": am["width"] - bm["width"], "height": am["height"] - bm["height"]},
            "aligned_downsample": downsample_comparison(before, after, bm, am, Image),
            "verdict": "Manual visual review required; more pixels, edges or changed noise proxies do not prove improved quality or authentic detail."}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", required=True)
    ap.add_argument("--before", required=True)
    ap.add_argument("--after", required=True)
    args = ap.parse_args()
    try:
        result = compare(args.root, args.before, args.after)
    except (Rejected, OSError) as exc:
        print(json.dumps({"status": "error", "reason": str(exc) if isinstance(exc, Rejected) else type(exc).__name__}))
        return 2
    print(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False))
    return 0 if result["status"] == "review" else 1


if __name__ == "__main__":
    sys.exit(main())
