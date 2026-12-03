# Make a first film

RC6 early access targets Windows 11 on x64 PCs. The standard installer includes Python and the native Studio and SVG renderer. Its first run downloads pinned FFmpeg tools. Optional Blender and local speech can be added later. The early-access installer is unsigned. [Windows installer and checksums](https://github.com/StickLoomStudios/stickloom/releases/tag/v0.1.0rc6) · [Windows installation and repair](RC6_WINDOWS.md)

## Render in Studio

1. Download [StickLoom Setup](https://stickloom-studios.pages.dev/download/) and leave **Open StickLoom Studio** selected at the end.
2. Click **Open Lantern current**. Choose a scene on the storyboard to see its artwork.
3. Select **Render video**, then **Play saved video**. A standard installation saves the MP4 to Downloads. The portable and isolated editions keep their own Downloads directory.

For an original project, select **Create with AI**, describe your film and copy the matching prompt. Send it to your chosen assistant, paste its JSON back into Studio and validate it before rendering. [AI authoring quickstart](AGENT_QUICK_START.md) · [Editable sample](../examples/first-film.json)

## Render from PowerShell

Start from an installed RC6 instance and downloaded or cloned source tree. Open PowerShell at the source tree root. The variables below apply to the current shell. Change the installation folder if you picked another location.

```powershell
$runtime = Join-Path $env:LOCALAPPDATA 'StickLoom Studios\Studio RC6\app\runtime'
$python = Join-Path $runtime 'python\python.exe'
$env:STICKLOOM_FFMPEG = Join-Path $runtime 'media\bin\ffmpeg.exe'
$env:STICKLOOM_FFPROBE = Join-Path $runtime 'media\bin\ffprobe.exe'
$env:STICKLOOM_RASTER_NATIVE = Join-Path $runtime 'native\stickloom-svg-probe.exe'

& $python -I -B -m stickloom.cli doctor
& $python -I -B -m stickloom.cli validate .\examples\first-film.json
& $python -I -B -m stickloom.cli render .\examples\first-film.json .\first-render --resolution 720p
```

Open **first-render\film.mp4**. That folder also contains **captions.vtt** and a render receipt. Use a fresh output path for each run. To see the packaged examples, run **example --help** under the same CLI. WSL evidence is documented by measured release version. [Platform verification](PLATFORMS.md)

## Troubleshooting

- If installation stalls on the video tools, reconnect and rerun Setup. The installer reuses a verified archive and can resume an interrupted download. [RC6 Windows guide](RC6_WINDOWS.md)
- If a project fails to validate, open the highlighted fields in Studio or run **validate** with the CLI. Start from an editable example and compare its required fields. [Authoring contract](AUTHORING_CONTRACT.md)
- If a previously rendered film appears under a different setting, select its original aspect and resolution in Studio. [Studio guide](STUDIO.md)
- For local speech, install **Local voice narration** and use the narration check. A silent project can render without Kokoro. [Model and voice assets](MODEL_LICENSES.md)

## Build from source

Contributors can install a clean Python 3.12 environment with the repository’s hash-locked dependencies and an editable checkout. [Contributor setup](../CONTRIBUTING.md)
