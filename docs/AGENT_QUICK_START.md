# Create with an AI coding agent

Give a coding assistant this release's link or local folder and one instruction.

> Read the StickLoom repository at [link or folder]. Follow its public agent instructions and ask before installing anything. Make a 20-second animated film about how a mechanical watch works. Deliver the finished MP4 and editable project.

A coding agent needs local filesystem and shell access to render. A chat assistant without execution can help write the storyboard or project.

In Studio select **Create with AI**, choose **Local coding agent**, and copy the generated prompt. Provide the matching installed release or its authoring kit to the agent. The command `stickloom authoring-contract` returns the schema, runtime constraints and current examples. Give the creator the editable project and point them to the real Studio preview, render and export controls.

## Create with AI in Studio

Use **Copy AI Prompt** with ChatGPT, Claude and other compatible chat models. Use **Copy DeepSeek Prompt** to include standalone instructions before the same version-specific contract, creative settings and examples. The founder tested this workflow with DeepSeek. Review the returned JSON and let Studio validate it on import. Use **Copy Coding Agent Prompt** for a local agent that can validate projects and render previews.


## Install and discover

- For Windows x64, follow [guided installation](../install/README.md). Pass `-InstallDir` to every launcher command if an isolated path is needed. Use installed Python with `-m stickloom.cli` if the command is absent from PATH.
- For RC6 Setup, see the [Windows package guide](RC6_WINDOWS.md) and the [copyable CLI walkthrough](getting-started.md#render-from-powershell). For a contributor checkout, use the [source setup](getting-started.md#build-from-source).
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
function stickloom { & $python -I -m stickloom.cli @args }
stickloom doctor
stickloom --help
```

Replace `stickloom-local` with the directory passed to `-InstallDir`. The default uses `$env:LOCALAPPDATA\StickLoomRC5Candidate`. The temporary `stickloom` function uses this managed installation for the current PowerShell session. Keep your own compatible FFmpeg pair on PATH if setup reused it. For pixel-compatible exports add `--raster compatibility`. See [managed paths](../install/README.md#managed-paths-for-coding-agents).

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
