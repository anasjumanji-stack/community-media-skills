# Community references (ideas, not dependencies)

This neutral reference index links to third-party projects whose public descriptions informed the evaluation topics. No third-party code, model, media, documentation excerpt, or installer is redistributed. Nothing here claims a partnership, endorsement, adoption, or benchmark against these tools.

| Public project | Official link | General idea | Upstream terms / review note |
|---|---|---|---|
| Upscayl | [Official repository](https://github.com/upscayl/upscayl) | Compare image enhancement against original assets rather than trusting a sharper-looking image. | Upstream AGPL-3.0; independently verify model terms and hardware compatibility before use. |
| Lap | [Official repository](https://github.com/julyx10/lap) | Organize authorized visual assets and review duplicates without destructive actions. | Upstream GPL-3.0-or-later; no adoption or private-library scanning. |
| TinyASR | [Official repository](https://github.com/dkaraush/tinyasr), [official model card](https://huggingface.co/TelegramMessenger/TinyASR) | Local speech-recognition screening, then independent short-window review of flagged captions. | Upstream Apache-2.0 code and stated model terms; VAD and training-data notices are separate. No runtime benchmark claimed. |
| INIForge | [Official repository](https://github.com/destrivate/INIForge) | Make configuration explicit and reviewable. | Upstream MIT declaration; not a dependency. |
| Pin | [Official repository](https://github.com/Sonnik73/Pin) | Keep explicit task checkpoints and review decisions. | Upstream GPL-3.0 declaration; not a dependency. |

No third-party project is included in the runtime. Verify licenses from the linked official repositories and exact versions before any future reuse or redistribution. The original scripts here use only Python's standard library and [FFmpeg](https://ffmpeg.org/legal.html) as a separately installed command-line tool; FFmpeg build licensing depends on its configuration and is not bundled.

