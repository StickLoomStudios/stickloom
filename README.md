# StickLoom

<img src="docs/media/stickloom-brand.png" width="64" height="64" alt="StickLoom logo">

<p><img src="docs/media/save-me-a-seat.webp" alt="An ivory bird hits a rooftop keeper's window in a storm, a scene from Save Me a Seat" width="960"></p>

Make editable animated films on your computer. StickLoom pairs a local visual Studio with a CLI for illustrated 2D scenes, mechanical Blender 3D and optional local narration.

[Create with an AI agent](docs/AGENT_QUICK_START.md) · [Download and install on Windows](#install-on-windows) · [Developer quick start](#manual-installation)

[Watch the flagship and making-of in the companion package](docs/MAGIC_FILM.md) · [Browse the showcase](docs/SHOWCASE.md) · [Measured Oxide performance](docs/PERFORMANCE_OXIDE.md)

## Create with AI in Studio

Open **Create with AI** and describe your animation. Choose **Copy AI Prompt** for ChatGPT, Claude or a compatible chat model, **Copy DeepSeek Prompt** for standalone instructions, or **Copy Coding Agent Prompt** for a local coding agent. Bring the generated project back with **Paste JSON**, drag and drop, or the file picker. Studio validates and previews the editable project locally.

The founder confirmed the DeepSeek standalone instructions helped in their test. Model output can vary.


## Install on Windows

1. Download [StickLoom for Windows](https://stickloom-studios.pages.dev/download/) on a Windows 11 x64 PC.
2. Open **StickLoom-Setup-x64.exe** and leave **Open StickLoom Studio** selected at the end of setup.
3. In Studio, open **Lantern current** and select **Render video**. Finished MP4s save to Downloads, and **Play saved video** reopens a matching render.

Setup includes the native Studio and SVG renderer. First install needs internet to download and verify the video tools. Rendering runs locally after setup. No administrator account or subscription is required. Local narration and Blender are optional. [Download details, checksums, repair and uninstall](install/README.md)

[Platform verification](docs/PLATFORMS.md) records the separate Ubuntu WSL2 trial.

<p><img src="docs/media/studio.png" alt="StickLoom Studio with an illustrated scene preview and storyboard" width="940"></p>

## Create with AI in Studio

Open **Create with AI**, describe an idea, and copy a prompt for Chat AI or a local coding agent. Import the editable JSON the AI returns. Preview a scene, revise it with your AI, then render and export the MP4 and project JSON. Studio can also copy a repair prompt for a rejected file.

[Creation workflow and supported formats](docs/AUTHORING_CONTRACT.md) · [Getting started](docs/EXTERNAL_TESTER.md)

## What you can make

- Illustrated stories and diagrams with editable SVG and frame-timed motion
- Mechanical assemblies, cutaways, annotations and flow diagrams through Blender
- Ordered 2D and 3D films at 30 fps through the montage CLI
- Local Puck narration and WebVTT captions
- Landscape and portrait exports from authored layouts

Studio supports an example gallery, project import and JSON editing, storyboard previews, render progress, cancellation, resume, playback and export. See [authoring](docs/AUTHORING.md) for schemas and working commands. See [known limitations](docs/KNOWN_ISSUES.md) for supported editing and production formats.

## Manual installation

Use Windows x64 Python 3.12 and an FFmpeg and FFprobe pair with librsvg, x264 and AAC. Keep the executables and shared libraries together. Add their directory to PATH or set the full executable paths in `STICKLOOM_FFMPEG` and `STICKLOOM_FFPROBE`. Use the wheel and pinned requirements from the same release archive.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --require-hashes -r requirements-release.txt
.\.venv\Scripts\python.exe -m pip install --no-deps .\stickloom-0.1.0rc5-py3-none-any.whl
.\.venv\Scripts\stickloom.exe doctor
.\.venv\Scripts\stickloom.exe studio --open
```

The [Blender 4.5 LTS](https://www.blender.org/releases/4-5/) integration accepts an installed Blender on PATH or an explicit `STICKLOOM_BLENDER` path. For speech, see [Kokoro model files](docs/MODEL_LICENSES.md). The software renders locally once these components are installed.

## Performance and hardware

The Windows reference laptop has a 12-thread Ryzen 5 6600H, 16 GB RAM and a 4 GB RTX 3050 Ti. In the measured Oxide development build, the 399-frame Lantern film exported in 4.18 seconds, down from 28.42 seconds in RC3. A 600-frame narrated revision reused nine of ten scenes and preserved the decoded narration and captions. [Measured workloads and limits](docs/PERFORMANCE_OXIDE.md)

## Project and contributors

StickLoom is maintained by StickLoom contributors. The Python CLI validates local project data. The managed Windows Studio uses Laravel Rust on loopback. Native SVG rendering handles eligible complex projects, FFmpeg encodes their output, and Blender renders mechanical scenes. [Architecture](ARCHITECTURE.md)

See [Contributing](CONTRIBUTING.md), the [roadmap and starter issues](docs/ROADMAP.md), and the [early-access tester guide](docs/EXTERNAL_TESTER.md). Core code and examples are Apache-2.0. The Blender integration is GPL-3.0-or-later. [Licenses](LICENSE) · [Third-party notices](THIRD_PARTY_NOTICES.md)
