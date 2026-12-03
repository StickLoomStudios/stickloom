# Windows guided install

## StickLoom Studio RC6 setup

On a Windows 11 x64 PC, open **StickLoom-Setup-x64.exe** and follow the setup screens. On first install, Setup downloads and verifies the video tools (about 92 MB). Leave **Open StickLoom Studio** selected on the last screen to launch Studio in Chrome or Edge. Open **Lantern current** to try a project or choose **Create with AI**.

You can add **Local voice narration** or **Blender for 3D animation** during setup or later in Studio Settings. These optional components require an internet connection when their downloads are unavailable locally. To repair Studio, run Setup again and choose the same folder. Projects stay in its `Data` folder. Completed films and captions save to Downloads. Use **Play saved video** in Studio to watch a matching render after reopening the project.

RC6 is an unsigned early-access build. Download it from the official site and use the SHA-256 manifest on GitHub to check the file before opening it. The release also provides a portable archive, third-party source and the upstream video tool references. [Official download](https://stickloom-studios.pages.dev/download/) · [RC6 release](https://github.com/StickLoomStudios/stickloom/releases/tag/v0.1.0rc6)

## RC5 and the scripted workflow

Extract `stickloom-0.1.0rc5-brand-windows-x64.zip` to a new regular folder and double-click **Try-StickLoom-RC5.cmd** to open the guided Windows setup. It uses its own install folder and browser profile. **Start-StickLoom.cmd** is the underlying scripted launcher. Use the Windows ZIP and SHA256SUMS from the same GitHub release. Keep the launcher, `install` and `windows-native` folders, wheel, requirements lock and checksum file together. Windows x64 is the guided setup target.

Compare `Get-FileHash -Algorithm SHA256 .\stickloom-0.1.0rc5-brand-windows-x64.zip` to the filename's entry in the release's separate `SHA256SUMS` before running the launcher.

The launcher opens Studio in your browser. Choose **Open Lantern current** on Home, or browse the **Examples** tab, then select **Render video**. The finished film plays locally and can be exported as MP4 alongside its captions.

Run these commands from the extracted bundle in PowerShell.

```powershell
.\Start-StickLoom.cmd -Action Doctor
.\Start-StickLoom.cmd -Action FirstFilm
.\Start-StickLoom.cmd -Action Setup -WithBlender
.\Start-StickLoom.cmd -Action Setup -WithKokoro
.\Start-StickLoom.cmd -Action Repair
.\Start-StickLoom.cmd -Action Uninstall
```

Setup uses `$env:LOCALAPPDATA\StickLoomRC5BrandCandidate` by default. Work and outputs live under its `Projects` directory. Uninstall removes the managed runtime, optional components and setup downloads. It leaves `Projects` available. `-InstallDir` selects a different regular folder. Pass it to every command when you use a custom location. Stop Studio before repairing or uninstalling.

Setup recognizes a compatible FFmpeg and FFprobe pair on PATH. Otherwise the launcher offers a verified 88 MiB FFmpeg download. The standalone Python archive is about 21 MiB and the locked Python libraries download from PyPI. Setup offers Blender (about 380 MiB) and the Puck model and voice vectors (about 183 MiB) only when requested. The download manifest records sources and SHA-256 digests. [Model and voice licensing](../docs/MODEL_LICENSES.md) · [Python Build Standalone](https://github.com/astral-sh/python-build-standalone) · [FFmpeg](https://ffmpeg.org/legal.html) · [Blender](https://docs.blender.org/manual/en/4.5/copyright.html)

A slow or interrupted packaged dependency transfer reports the attempt and saved bytes. If setup stops, open **Start-StickLoom.cmd** again to resume retained transfers. Completed archives pass their full published length and SHA-256 checks before extraction. An integrity failure needs a fresh transfer.

If disk space is limited, free enough room for the archives and their extracted runtime, then run Repair. A hash failure can indicate a wrong or incomplete release file. Extract a fresh copy and verify it against the release checksums. Use an available candidate port such as `-Port 8837` if the default 8836 is occupied. The founder trial launcher chooses among 8836, 8837 and 8838. The [manual installation](../README.md) is available for custom environments and independently installed tools.


## Managed paths for coding agents

The directory passed as `-InstallDir` contains `runtime/python/python.exe`, `runtime/native` and `Projects`. If setup installed the managed FFmpeg pair, it appears under `runtime/media/bin`. Optional Blender and Kokoro components appear under `extras/blender/blender.exe` and `extras/kokoro`. A compatible FFmpeg pair supplied on PATH keeps its existing location. The [agent quick start](../docs/AGENT_QUICK_START.md#install-and-discover) gives direct command examples.

![StickLoom brand icon](../docs/media/stickloom-brand.png)

The native Windows Studio includes the StickLoom icon. Use install/stickloom.ico for any Windows shortcut you create. Chrome owns the browser window and displays the StickLoom favicon on the Studio tab.
