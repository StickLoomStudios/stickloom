# Windows guided install

Extract `stickloom-0.1.0rc4-windows-x64.zip` to a regular folder and double-click **Start-StickLoom.cmd**. The complete delivery archive contains this Windows ZIP alongside the source and showcases. Keep the launcher, `install` and `windows-native` folders, wheel, requirements lock and checksum file together. Windows x64 is the guided setup target.

Compare `Get-FileHash -Algorithm SHA256 .\stickloom-0.1.0rc4-windows-x64.zip` to the filename's entry in the release's separate `SHA256SUMS` before running the launcher.

The final Windows ZIP digest is `01ccf91404ff7062fb6a50342e4ea6948618044a571fb11777d5453b31ea43e3`. The clean first-film run took 173.613 seconds including the local ZIP transfer and pinned base-provider downloads. Network speed and local tool availability affect setup time. [Release evidence](../docs/RC4_RELEASE.md)

The launcher opens Studio in your browser. Choose **Open Lantern current** or another gallery example, then select **Render video**. The finished film plays locally and can be exported as MP4 alongside its captions.

Run these commands from the extracted bundle in PowerShell.

```powershell
.\Start-StickLoom.cmd -Action Doctor
.\Start-StickLoom.cmd -Action FirstFilm
.\Start-StickLoom.cmd -Action Setup -WithBlender
.\Start-StickLoom.cmd -Action Setup -WithKokoro
.\Start-StickLoom.cmd -Action Repair
.\Start-StickLoom.cmd -Action Uninstall
```

Setup uses `$env:LOCALAPPDATA\StickLoomOxide` by default. Work and outputs live under its `Projects` directory. Uninstall removes the managed runtime, optional components and setup downloads. It leaves `Projects` available. `-InstallDir` selects a different regular folder. Pass it to every command when you use a custom location. Stop Studio before repairing or uninstalling.

Setup recognizes a compatible FFmpeg and FFprobe pair on PATH. Otherwise the launcher offers a verified 88 MiB FFmpeg download. The standalone Python archive is about 21 MiB and the locked Python libraries download from PyPI. Setup offers Blender (about 380 MiB) and the Puck model and voice vectors (about 183 MiB) only when requested. The download manifest records sources and SHA-256 digests. [Model and voice licensing](../docs/MODEL_LICENSES.md) · [Python Build Standalone](https://github.com/astral-sh/python-build-standalone) · [FFmpeg](https://ffmpeg.org/legal.html) · [Blender](https://www.blender.org/about/license/)

If disk space is limited, free enough room for the archives and their extracted runtime, then run Repair. A hash failure can indicate a wrong or incomplete release file. Extract a fresh copy and verify it against the release checksums. If port 8779 is in use, open the existing Studio instance or pass `-Port 8780`. The [manual installation](../README.md) is available for custom environments and independently installed tools.


## Managed paths for coding agents

The directory passed as `-InstallDir` contains `runtime/python/python.exe`, `runtime/native` and `Projects`. If setup installed the managed FFmpeg pair, it appears under `runtime/media/bin`. Optional Blender and Kokoro components appear under `extras/blender/blender.exe` and `extras/kokoro`. A compatible FFmpeg pair supplied on PATH keeps its existing location. The [agent quick start](../docs/AGENT_QUICK_START.md#install-and-discover) gives direct command examples.
