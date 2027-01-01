---
name: media-delivery-profile-builder
description: Construct an explicit offline video delivery profile from source dimensions, rate and duration plus user-approved target geometry, crop mode, codecs and bitrates. Declarative planning and size estimates only; no encoding or platform checks.
---

# Build a delivery profile

Use when planning conversion of an existing media source to a target, not when validating a rendered file. Obtain source pixel dimensions, display orientation, exact frame rate and duration from verified metadata. The schema assumes already upright, square-pixel source pixels; normalize rotation or non-square sample aspect separately before using this helper. Choose the target based on actual user or project requirements. A profile is not proof that a platform accepts it.

The helper supports a narrow declarative output: MP4 with H.264 and AAC, square pixels and even dimensions. It neither invents required settings nor probes installed encoders. Supply explicit rates and bitrates. Example:

```sh
python scripts/build.py < approved_profile.json
```

```json
{
  "source":{"width":1920,"height":1080,"fps_num":24000,"fps_den":1001,"duration_ms":20000},
  "target":{"width":720,"height":1280,"fps_num":30,"fps_den":1,
            "video_codec":"h264","audio_codec":"aac","container":"mp4",
            "video_kbps":3500,"audio_kbps":128,"audio_sample_rate":48000},
  "geometry":"fit",
  "approved_crop":false
}
```

Use geometry fit to preserve all source pixels (aspect-fit, centered letterbox/pillarbox). Geometry crop is allowed only with explicit approved_crop true; it means a center crop to the target aspect, not intelligent subject tracking, and may cut important content. Review the reported crop fraction and framing visually; a center crop can be inappropriate even when authorized. The script computes an even-pixel crop or fit using rational arithmetic and conservative flooring: minor pixel rounding may alter final aspect very slightly. It reports all padding/crop dimensions, without stretching an image to pretend the aspect matches. Upscaling and output frame rates above source are flagged; an encoded higher frame rate does not create actual source motion. No retiming recommendation; preserve the specified duration; renderer must handle frame-rate conversion separately.

Bitrate size = (video kbps + audio kbps) × duration_seconds × 1000 / 8, nominal decimal bytes, excluding MP4 overhead and variable-rate fluctuation. No guaranteed file limit or encoder availability. No source files read, FFmpeg executed, network, upload or publishing. Validate the actually encoded output separately with media inspection, full decode, audio/visual review and current target requirements.
