# Create with an AI coding agent

Give a coding assistant this release's link or local folder and one instruction.

> Read the StickLoom repository at [link or folder]. Follow its public agent instructions and ask before installing anything. Make a 20-second animated film about how a mechanical watch works. Deliver the finished MP4 and editable project.

A coding agent needs local filesystem and shell access to render. A chat assistant without execution can help write the storyboard or project.

## Install and discover

- For Windows x64, follow [guided installation](../install/README.md). Pass `-InstallDir` to every launcher command if an isolated path is needed. Use installed Python with `-m stickloom.cli` if the command is absent from PATH.
- For manual setup, follow [the README](../README.md#manual-installation) with the matching wheel and hashed requirements.
- `stickloom doctor` emits JSON. Exit 0 indicates 2D readiness. Use `python release/check_environment.py` from the source snapshot for optional dependencies. Pass `--require 3d` and/or `--require narration --models PATH`. The probe installs nothing. See [capabilities](capabilities.json).

After guided installation in a chosen directory on Windows, run:

```powershell
$root = (Resolve-Path ".\stickloom-local").Path
$python = Join-Path $root "runtime\python\python.exe"
$media = Join-Path $root "runtime\media\bin"
$env:STICKLOOM_STUDIO_NATIVE = Join-Path $root "runtime\native\stickloom-studio.exe"
$env:STICKLOOM_RASTER_NATIVE = Join-Path $root "runtime\native\stickloom-svg-probe.exe"
if (Test-Path (Join-Path $media "ffmpeg.exe")) {
    $env:STICKLOOM_FFMPEG = Join-Path $media "ffmpeg.exe"
    $env:STICKLOOM_FFPROBE = Join-Path $media "ffprobe.exe"
}
$blender = Join-Path $root "extras\blender\blender.exe"
if (Test-Path -LiteralPath $blender -PathType Leaf) {
    $env:STICKLOOM_BLENDER = $blender
}
function stickloom { & $python -I -m stickloom.cli @args }
stickloom doctor
stickloom --help
```

Replace `stickloom-local` with the directory passed to `-InstallDir`. The default uses `$env:LOCALAPPDATA\StickLoomOxide`. The temporary `stickloom` function uses this managed installation for the current PowerShell session. Keep your own compatible FFmpeg pair on PATH if setup reused it. For pixel-compatible exports add `--raster compatibility`. See [managed paths](../install/README.md#managed-paths-for-coding-agents).

If you install the optional Blender component afterward, reload the snippet in your current PowerShell session. For an existing Blender installation, set `STICKLOOM_BLENDER` to its executable path or use its existing PATH entry. For a voiced 2D project with managed Kokoro, pass `--models (Join-Path $root 'extras\kokoro')` to `stickloom render`.

| Mode | Starter | Validate |
| --- | --- | --- |
| 2D | `stickloom example lantern-current project.json` | `stickloom validate project.json` |
| Blender | `stickloom example cam-and-follower mechanism.json` | `stickloom 3d validate mechanism.json` |
| Ordered 2D/3D | [Authoring guide](AUTHORING.md#ordered-montage) | `stickloom mix montage.json empty-output --validate` |

Preview with `stickloom render project.json preview --resolution 360p` or `stickloom 3d --output preview3d --profile preview run mechanism.json`. Inspect actual shots, correct defects and verify full decode. In a silent project the required editable line can still appear in the VTT sidecar. Use the stream receipt to verify whether audio exists. [Authoring and repair](AUTHORING.md)

## Copyable requests

- **First film.** Use StickLoom at [link or folder] to explain how a seed opens in 15 seconds. Deliver the project and MP4.
- **Narration.** Use StickLoom at [link or folder] to explain photosynthesis. Deliver narrated MP4, captions and source.
- **Blender.** Use StickLoom at [link or folder] to animate a cam and follower. Make its contact point readable.
- **Illustrated story.** Use StickLoom at [link or folder] to make a dialogue-free short about a paper bird.
- **Revision.** Use StickLoom to clarify the action in scene three. Preserve the other scenes and reuse the trusted cache if eligible.
- **Batch.** Make separate StickLoom films from these briefs. Validate each and return each MP4, editable project and receipt.

[Skill installation and compatibility](AGENT_COMPATIBILITY.md) · [Security](../SECURITY.md)
