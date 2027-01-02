---
name: local-rgba-premultiplied-buffer
description: Export an explicitly declared straight-alpha 8-bit RGBA PNG to a native-size premultiplied raw RGBA8 upload buffer with verified alpha preservation, per-channel integer rounding, stride and SHA-256 receipt. Use only for render pipelines documented to expect encoded-channel premultiplication.
---

# Export a premultiplied RGBA8 raw buffer

Use an explicitly authorized single-frame straight-alpha PNG and a renderer whose upload format is known to require premultiplied, encoded-channel, 8-bit RGBA. The script does not infer alpha representation from pixels. Confirm both assumptions; do not premultiply an already premultiplied asset and do not use this for a linear-light or color-managed pipeline.

```sh
(set -C; python scripts/premultiply.py --root ./approved-art --image sprite.png \
  --input-alpha straight --arithmetic encoded-channel > new-sprite.rgba)
```

Output is **raw bytes**, not a PNG, and should not be labeled PNG. Pixel order is row-major from top left, channels R,G,B,A, stride width×4 bytes, no header or row padding. For each original RGB channel v and alpha a, new value is floor((v×a+127)/255), alpha is unchanged. Alpha zero produces zero RGB, opaque pixels are unchanged; translucent RGB is quantized irreversibly. The integer operation is intentionally on encoded channel values, not a linear-light transform. Retain the original straight-alpha PNG.

The JSON receipt on stderr includes width, height, stride, byte count, alpha/format details, input/output SHA-256. Keep it with the buffer. The script verifies exact alpha preservation, bounded rounding residual, all premultiplied channels ≤ alpha and opaque pixel equality before output. This is a data transform, not a color-management, texture upload, blend-state, or visual-quality guarantee. Use the correct premultiplied blend configuration and inspect a rendered result. No resizing, metadata conversion, decoding of unsupported 16-bit PNG, art synthesis, network, or publication.

Input is a single explicitly named regular PNG basename, no symlink or traversal, 8-bit RGBA only (validated native PNG header), 1024×1024 maximum and 4 MiB compressed, no animation or color-profile/transfer metadata. Uses locally available Pillow; no installation. Use a new destination only: shell redirection may create an empty file if input is rejected. Exit 0 complete raw buffer plus receipt; exit 2 invalid input with no buffer.

```sh
python -B -m unittest discover -s scripts -p test_premultiply.py -v
```
