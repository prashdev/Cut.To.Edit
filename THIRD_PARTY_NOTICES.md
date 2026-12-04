# Third-party notices

Cut To Edit is distributed under the [Cut To Edit Source-Available License](LICENSE). It relies on the
third-party components below. Each is used under its own licence. Nothing here changes those licences.

## Downloaded on first use (not included in this repository)

| Component | Use | Licence |
|---|---|---|
| NVIDIA Parakeet-TDT 0.6B v2 speech model (int8 ONNX export via sherpa-onnx) | word-timed transcription | CC-BY-4.0 |
| MediaPipe Selfie Segmentation model | cutting the speaker out of the background | Apache-2.0 |
| Chromium (installed by Playwright) | drawing captions and graphics | BSD-style (Chromium licences) |

Parakeet-TDT 0.6B v2 is © NVIDIA Corporation, licensed under CC-BY-4.0 (https://creativecommons.org/licenses/by/4.0/).

## Python libraries (installed from PyPI)

| Library | Licence |
|---|---|
| mcp (Model Context Protocol SDK) | MIT |
| numpy | BSD-3-Clause |
| opencv-python-headless | Apache-2.0 (bundles FFmpeg under LGPL) |
| playwright | Apache-2.0 |
| ai-edge-litert | Apache-2.0 |
| sherpa-onnx | Apache-2.0 |
| soundfile | BSD-3-Clause |
| imageio-ffmpeg | BSD-2-Clause (downloads an FFmpeg binary licensed GPL/LGPL) |

## Fonts (bundled)

16 font families in `cuttoedit/engine/templates/fonts/`. They are licensed under the SIL Open Font
License 1.1. The copyright lines and full licence text are in
[`cuttoedit/engine/templates/fonts/OFL.txt`](cuttoedit/engine/templates/fonts/OFL.txt).

## Original content

The music, sound effects, templates, graphics engine, icons and website are original work by Cutting
Film Entertainment. They are covered by the Cut To Edit licence. The music and sound effects are made
with code at render time and carry no third-party rights.

No third-party logos are included. Product names such as Claude, ChatGPT, Codex, Instagram, YouTube
and TikTok are trademarks of their owners. They are used only to describe compatibility.

## Fluent Emoji (website only)
The 3D emoji on the website (`docs/emoji/`) are Microsoft Fluent Emoji, © Microsoft Corporation, used under the MIT License (see `docs/emoji/LICENSE.txt`).
