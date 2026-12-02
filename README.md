# StickLoom

<p><img src="docs/media/save-me-a-seat.webp" alt="An ivory bird hits a rooftop keeper's window in a storm, a scene from Save Me a Seat" width="960"></p>

StickLoom is an open-source, Rust-powered animation studio for humans and AI agents. Create editable illustrated 2D and mechanical 3D films, then render them locally with Windows Studio or the CLI. Optional Kokoro narration also runs locally.

[Create with an AI agent](docs/AGENT_QUICK_START.md) · [Download and install on Windows](#install-on-windows) · [Developer quick start](#manual-installation)

[Watch the flagship and making-of in the companion package](docs/MAGIC_FILM.md) · [Browse the showcase](docs/SHOWCASE.md) · [Measured Oxide performance](docs/PERFORMANCE_OXIDE.md)

## Copy Agent Prompt

Give a compatible coding agent the StickLoom repository URL and paste this prompt.

```text
Use the StickLoom repository URL I provided. Read AGENTS.md and the StickLoom skill. Check the local environment, and ask before installing dependencies. Make a 15-second editable animation explaining why a shadow changes as a light moves. Validate the project, render and inspect a preview, revise if needed, then deliver the MP4, editable JSON, and any captions. Keep the render local.
```

An agent needs local shell and file access. [Agent workflow and tested clients](docs/AGENT_QUICK_START.md) · [Editable examples](docs/SHOWCASE.md)

## Install on Windows

1. Get `stickloom-0.1.0rc4-windows-x64.zip` and `SHA256SUMS` from the release, verify the checksum, and extract the ZIP into a writable folder.
2. Double-click **Start-StickLoom.cmd**. The launcher lists download sizes and waits for approval before setup.
3. In Studio, choose **Open Lantern current**, then **Render video**. Play the finished film or export the MP4 and captions.

Setup uses a per-user folder and includes the prebuilt native Studio and SVG renderer. It needs no admin credentials or account. Blender and Kokoro are optional. [Download and license details, repair, uninstall](install/README.md)

[Platform verification](docs/PLATFORMS.md) records the separate Ubuntu WSL2 trial.

The final RC4 Windows archive passed a fresh installation and first film in 173.613 seconds, including local ZIP acquisition and pinned provider downloads. [Exact release and test scope](docs/RC4_RELEASE.md)

<p><img src="docs/media/studio.png" alt="StickLoom Studio with an illustrated scene preview and storyboard" width="940"></p>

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
.\.venv\Scripts\python.exe -m pip install --no-deps .\stickloom-0.1.0rc4-py3-none-any.whl
.\.venv\Scripts\stickloom.exe doctor
.\.venv\Scripts\stickloom.exe studio --open
```

The [Blender 4.5 LTS](https://www.blender.org/releases/4-5/) integration accepts an installed Blender on PATH or an explicit `STICKLOOM_BLENDER` path. For speech, see [Kokoro model files](docs/MODEL_LICENSES.md). The software renders locally once these components are installed.

## Performance and hardware

Across three matched runs on a Windows laptop, the two-minute illustrated workload went from 237.106 to 29.532 seconds. The 399-frame Lantern example went from 28.416 to 4.180 seconds. The tested native executables ship in RC4. Native CPU SVG rasterization drove the gain. The standalone Blender timing stayed flat and exact RC4 Studio startup was slower than RC3. [Measured workloads and limits](docs/PERFORMANCE_OXIDE.md)

## Project and contributors

Created by David Gachuki and maintained by StickLoom contributors. The Python CLI validates and evaluates local project data. The managed Windows Studio uses Laravel Rust on loopback. CPU Rust/resvg rasterizes eligible SVG projects, FFmpeg encodes their output, and Blender renders mechanical scenes. [Architecture](ARCHITECTURE.md)

See [Contributing](CONTRIBUTING.md), the [roadmap and starter issues](docs/ROADMAP.md), and the [early-access tester guide](docs/EXTERNAL_TESTER.md). Core code and examples are Apache-2.0. The Blender integration is GPL-3.0-or-later. [Licenses](LICENSE) · [Third-party notices](THIRD_PARTY_NOTICES.md)
