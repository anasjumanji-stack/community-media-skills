#!/usr/bin/env python3
"""Bounded, explicit-list, non-destructive duplicate review; no shell or network."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePath
import stat
import sys

MAX_FILES = 100
MAX_FILE_BYTES = 256 * 1024 * 1024
MAX_TOTAL_BYTES = 1024 * 1024 * 1024
MAX_IMAGE_PIXELS = 16_000_000
MEDIA_SUFFIXES = {
    ".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".tif", ".tiff", ".svg",
    ".mp4", ".mov", ".mkv", ".webm", ".m4v", ".wav", ".mp3", ".m4a", ".aac",
    ".flac", ".ogg", ".opus", ".srt", ".vtt",
}
STILL_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}
DENIED_PARTS = {
    "private", "credentials", "credential", "secrets", "secret", "passwords",
    "password", "keys", "tokens", "token", "personal", "identity", "identities",
}
MASK = (1 << 64) - 1


class Rejected(ValueError):
    """An input was not eligible for a bounded local review."""


def _safe_part(part: str) -> None:
    if (not part or part in {".", ".."} or part.startswith(".")
        or part.casefold() in DENIED_PARTS or any(c in part for c in "*?[]\\:\x00")
        or any(ord(c) < 32 or ord(c) == 127 for c in part)):
        raise Rejected("unsafe or hidden path component")


def _parts(value: str) -> tuple[str, ...]:
    # Do not normalize away traversal, repeated path components, or leading '/'.
    if not value or value.startswith("/") or PurePath(value).is_absolute():
        raise Rejected("file paths must be explicit relative paths")
    raw = value.split("/")
    for part in raw:
        _safe_part(part)
    if Path(raw[-1]).stem.casefold() in DENIED_PARTS:
        raise Rejected("private or sensitive filename is outside scope")
    if Path(raw[-1]).suffix.casefold() not in MEDIA_SUFFIXES:
        raise Rejected("unsupported media filename extension")
    return tuple(raw)


def _platform() -> None:
    if (os.name != "posix" or not hasattr(os, "O_NOFOLLOW")
        or not hasattr(os, "O_DIRECTORY") or os.open not in os.supports_dir_fd
        or os.stat not in os.supports_dir_fd or os.stat not in os.supports_follow_symlinks):
        raise Rejected("safe directory-relative no-follow opens are not available")


def _open_dir_chain(path: Path) -> int:
    """Open absolute path one component at a time; never traverse a symlink."""
    if not path.is_absolute():
        raise Rejected("root not absolute internally")
    fd = os.open("/", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        for part in path.parts[1:]:
            _safe_part(part)
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = child
        return fd
    except BaseException:
        os.close(fd)
        raise


def _root_fd(raw_root: str) -> int:
    _platform()
    cwd = Path.cwd()
    if cwd == Path("/") or cwd == Path.home():
        raise Rejected("run from a specific authorized project directory, not the filesystem/home root")
    raw = Path(raw_root)
    if ".." in raw_root.split("/") or any(ord(c) < 32 or ord(c) == 127 for c in raw_root):
        raise Rejected("root traversal is forbidden")
    root = raw if raw.is_absolute() else cwd / raw
    # Path is lexical: no resolve() or implicit traversal of symlink destinations.
    try:
        root.relative_to(cwd)
    except ValueError:
        raise Rejected("root must be the working directory or a child of it") from None
    if root == Path("/") or root == Path.home():
        raise Rejected("broad root forbidden")
    return _open_dir_chain(root)


def _open_file(root_fd: int, parts: tuple[str, ...]) -> int:
    """Use anchored descriptors for every parent and final file; reject symlinks."""
    dfd = os.dup(root_fd)
    try:
        for part in parts[:-1]:
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=dfd)
            os.close(dfd)
            dfd = child
        # Pre-check rejects FIFOs/devices/directories, O_NONBLOCK prevents FIFO hangs on a race.
        st = os.stat(parts[-1], dir_fd=dfd, follow_symlinks=False)
        if not stat.S_ISREG(st.st_mode):
            raise Rejected("not a regular file (symlink/special file/directory refused)")
        fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=dfd)
        opened = os.fstat(fd)
        if not stat.S_ISREG(opened.st_mode) or (st.st_dev, st.st_ino) != (opened.st_dev, opened.st_ino):
            os.close(fd)
            raise Rejected("file changed between validation and opening")
        return fd
    finally:
        os.close(dfd)


def _identity(st: os.stat_result) -> tuple[int, int, int, int, int]:
    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)


def _hash_fd(fd: int, limit: int) -> tuple[str, int]:
    h = hashlib.sha256()
    count = 0
    while count < limit:
        chunk = os.read(fd, min(1024 * 1024, limit - count))
        if not chunk:
            break
        count += len(chunk)
        if count > limit:
            raise Rejected("file exceeds remaining bounded byte budget")
        h.update(chunk)
    return h.hexdigest(), count


def _pillow():
    try:
        from PIL import Image
        return Image
    except ImportError:
        return None


def _dhash_fd(fd: int, image_module) -> tuple[int, int, int]:
    os.lseek(fd, 0, os.SEEK_SET)
    # Use duplicate of already authorized open descriptor; no path re-open.
    with os.fdopen(os.dup(fd), "rb") as src, image_module.open(src) as image:
        width, height = image.size
        if width <= 0 or height <= 0 or width * height > MAX_IMAGE_PIXELS:
            raise Rejected("optional image decode exceeds pixel budget")
        if getattr(image, "is_animated", False):
            raise Rejected("animated image excluded from still similarity review")
        # Pillow may use a different codec than the filename; restrict actual formats.
        if image.format not in {"PNG", "JPEG", "WEBP", "BMP", "TIFF"}:
            raise Rejected("unsupported actual still-image format")
        resample = getattr(image_module, "Resampling", image_module).BILINEAR
        small = image.convert("L").resize((9, 8), resample)
        values = list(small.get_flattened_data() if hasattr(small, "get_flattened_data") else small.getdata())
        value = 0
        for y in range(8):
            for x in range(8):
                value = (value << 1) | int(values[y * 9 + x] > values[y * 9 + x + 1])
        return value & MASK, width, height


def _hamming(a: int, b: int) -> int:
    return (a ^ b).bit_count()


def review(root: str, files: list[str], similarity: bool = False) -> dict:
    if not files or len(files) > MAX_FILES:
        raise Rejected(f"provide 1 to {MAX_FILES} explicit files")
    if len(set(files)) != len(files):
        raise Rejected("repeated path arguments are not independent files")
    root_fd = _root_fd(root)
    pillow = _pillow() if similarity else None
    remaining = MAX_TOTAL_BYTES
    entries = []
    hashes: dict[str, list[str]] = {}
    images: list[tuple[str, str, int, int, int]] = []
    try:
        for raw in files:
            entry = {"path": raw, "status": "error"}
            fd = None
            try:
                parts = _parts(raw)
                fd = _open_file(root_fd, parts)
                before = os.fstat(fd)
                cap = min(MAX_FILE_BYTES, remaining)
                if before.st_size > cap:
                    raise Rejected("file exceeds bounded byte budget")
                # Charge declared size before hashing, so failed or mutating inputs
                # cannot be repeated to bypass the total read budget.
                remaining -= before.st_size
                digest, count = _hash_fd(fd, before.st_size)
                if count != before.st_size or _identity(os.fstat(fd)) != _identity(before):
                    raise Rejected("file changed during hashing")
                img = None
                if similarity and Path(raw).suffix.casefold() in STILL_SUFFIXES:
                    if pillow is None:
                        entry["similarity_status"] = "unavailable: Pillow not installed"
                    else:
                        try:
                            img = _dhash_fd(fd, pillow)
                            entry["similarity_status"] = "sampled"
                        except (Rejected, OSError, ValueError, pillow.DecompressionBombError) as exc:
                            entry["similarity_status"] = f"skipped: {type(exc).__name__}"
                if _identity(os.fstat(fd)) != _identity(before):
                    raise Rejected("file changed during image review")
                entry.update(status="ok", sha256=digest, size_bytes=count)
                hashes.setdefault(digest, []).append(raw)
                if img:
                    images.append((raw, digest, *img))
            except (OSError, Rejected) as exc:
                # Do not include absolute path details or arbitrary exception text for OS errors.
                entry["error"] = str(exc) if isinstance(exc, Rejected) else f"file inaccessible: {type(exc).__name__}"
            finally:
                if fd is not None:
                    os.close(fd)
                entries.append(entry)
    finally:
        os.close(root_fd)
    pairs = []
    for i, (a, ha, da, wa, hea) in enumerate(images):
        for b, hb, db, wb, heb in images[i + 1:]:
            if ha == hb:
                continue
            # Conservative 5% aspect-ratio check; fixed maximum 5 differing bits.
            ratio_a, ratio_b = wa / hea, wb / heb
            if abs(ratio_a - ratio_b) / max(ratio_a, ratio_b) > 0.05:
                continue
            distance = _hamming(da, db)
            if distance <= 5:
                pairs.append({"paths": [a, b], "dhash_hamming_distance": distance,
                              "status": "visual similarity candidate; review manually"})
    return {
        "files_requested": len(files),
        "files_hashed": sum(e["status"] == "ok" for e in entries),
        "files_with_errors": sum(e["status"] != "ok" for e in entries),
        "similarity_requested": similarity,
        "similarity_available": bool(pillow) if similarity else None,
        "exact_duplicate_groups": [{"sha256": h, "paths": names} for h, names in hashes.items() if len(names) > 1],
        "similar_image_candidates": pairs,
        "entries": entries,
        "notice": "Read-only review. No automatic deletion or modification; similarity is not proof of identical art or rights.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, help="explicit authorized directory inside current working directory")
    parser.add_argument("--file", action="append", required=True, help="explicit relative media path; repeat for each file")
    parser.add_argument("--similarity", action="store_true", help="optional still-image dHash (Pillow if installed)")
    args = parser.parse_args()
    try:
        result = review(args.root, args.file, args.similarity)
    except (Rejected, OSError) as exc:
        print(json.dumps({"status": "error", "error": str(exc) if isinstance(exc, Rejected) else type(exc).__name__}))
        return 2
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return int(result["files_with_errors"] > 0)


if __name__ == "__main__":
    sys.exit(main())
