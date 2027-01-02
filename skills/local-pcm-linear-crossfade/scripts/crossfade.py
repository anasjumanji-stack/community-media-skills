"""Bounded, sample-exact linear splice for two authorized PCM clips."""
import argparse
import io
import json
import os
import re
import stat
import struct
import sys
import wave

NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,95}\.wav", re.ASCII)
LIMIT = 24 * 1024 * 1024


def read_wave(rootfd, name):
    if not NAME.fullmatch(name):
        raise ValueError("WAV basename required")
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=rootfd)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or not 44 <= info.st_size <= LIMIT:
            raise ValueError("invalid file")
        with os.fdopen(fd, "rb", closefd=False) as source:
            raw = source.read(LIMIT + 1)
        after = os.fstat(fd)
        if len(raw) != info.st_size or after.st_size != info.st_size or after.st_mtime_ns != info.st_mtime_ns:
            raise ValueError("input changed")
    finally:
        os.close(fd)
    return decode(raw)


def decode(raw):
    with wave.open(io.BytesIO(raw), "rb") as source:
        rate, channels, count = source.getframerate(), source.getnchannels(), source.getnframes()
        if not (8000 <= rate <= 48000 and channels in (1, 2) and source.getsampwidth() == 2 and source.getcomptype() == "NONE" and 1 <= count <= rate * 120):
            raise ValueError("unsupported WAV format")
        pcm = source.readframes(count)
    if len(pcm) != count * channels * 2:
        raise ValueError("truncated PCM")
    return rate, channels, count, pcm


def encode(rate, channels, pcm):
    stream = io.BytesIO()
    with wave.open(stream, "wb") as target:
        target.setnchannels(channels)
        target.setsampwidth(2)
        target.setframerate(rate)
        target.writeframes(pcm)
    return stream.getvalue()


def rounded(numerator, denominator):
    sign = -1 if numerator < 0 else 1
    return sign * ((2 * abs(numerator) + denominator) // (2 * denominator))


def crossfade(left, right, overlap):
    rate, channels, a, x = left
    rb, cb, b, y = right
    if (rb, cb) != (rate, channels):
        raise ValueError("clip formats differ")
    if type(overlap) is not int or not 2 <= overlap <= min(a, b, rate * 5):
        raise ValueError("overlap out of bounds")
    if a + b - overlap > rate * 120:
        raise ValueError("output too long")
    stride = channels * 2
    fade = bytearray(overlap * stride)
    denominator = overlap - 1
    for frame in range(overlap):
        for channel in range(channels):
            j = (frame * channels + channel) * 2
            u = struct.unpack_from("<h", x, (a - overlap) * stride + j)[0]
            v = struct.unpack_from("<h", y, j)[0]
            mixed = rounded(u * (denominator - frame) + v * frame, denominator)
            struct.pack_into("<h", fade, j, mixed)
    pcm = x[:(a - overlap) * stride] + fade + y[overlap * stride:]
    result = encode(rate, channels, pcm)
    if decode(result) != (rate, channels, a + b - overlap, pcm):
        raise ValueError("output verification failed")
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True)
    parser.add_argument("--left", required=True)
    parser.add_argument("--right", required=True)
    parser.add_argument("--overlap", required=True, type=int)
    args = parser.parse_args()
    try:
        if args.left == args.right:
            raise ValueError("distinct input basenames required")
        rootfd = os.open(args.root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            left = read_wave(rootfd, args.left)
            right = read_wave(rootfd, args.right)
        finally:
            os.close(rootfd)
        output = crossfade(left, right, args.overlap)
    except (ValueError, OSError, EOFError, wave.Error, OverflowError) as exc:
        print(json.dumps({"ok": False, "reason": "invalid_or_incompatible_input"}), file=sys.stderr)
        return 2
    sys.stdout.buffer.write(output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
