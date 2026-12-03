# StickLoom Studio RC6 for Windows

Open **StickLoom-Setup-x64.exe**, select the installation folder and choose any optional components. Setup includes Python and both Rust binaries. The first installation needs internet to download and verify the FFmpeg video tools (about 92 MB). Rendering runs locally after setup. The Windows wizard opens Studio at the end when **Open StickLoom Studio** is selected. Windows 11 x64 is the supported target.

## Windows security prompts

The RC6 preview setup is unsigned. Windows may identify the publisher as unknown. Microsoft Defender SmartScreen may display a reputation warning, and Smart App Control or a managed Windows policy may block the installer. Download only from the [official release](https://github.com/StickLoomStudios/stickloom/releases/tag/v0.1.0rc6) and compare the SHA-256 digest with the `SHA256SUMS` file from that release. A matching checksum identifies the release file. It does not add a publisher signature or override an organization’s policy. If the file differs, the warning is unclear, or Windows blocks it, stop and use the [official support route](https://stickloom-studios.pages.dev/contact/). Keep Windows protections enabled. [Microsoft’s Windows Security guide](https://support.microsoft.com/en-us/windows/security/windows-security/app-browser-control-in-the-windows-security-app)

## Components and maintenance

- Local Puck speech uses a 183 MiB download. Setup verifies both files and generates a real local audio sample before enabling Puck. If synthesis fails, silent 2D projects remain available. Use **Settings**, **Install or repair components** to retry. Reopen Studio after an optional component changes.
- Blender 4.5.17 LTS is a separate 380 MiB download. It is optional for SVG projects. Setup checks and reuses downloads in `Data/cache/downloads` and recognizes retained files in the earlier cache location. Interrupted downloads keep their partial data. All dependency downloads use HTTPS and are checked against the bundled hashes.
- To repair the app-local runtime, close Studio from **Settings** and re-open the same setup executable with the same installation folder. To remove the application, use the Windows installed-apps page. Projects, preferences, browser profile and component download data stay in the installation's `Data` folder. Finished MP4s and captions save to Downloads and are retained on removal.
- To use the portable archive, extract it into a dedicated folder and open **StickLoom Studio.exe**. The first launch prepares the video tools. It keeps its own `Data` folder and Chrome or Edge profile, and saves films to `Data/Downloads`. The portable archive leaves Windows shortcuts and registration alone.
- RC6 uses a separate location and starts on an available loopback port. To continue an RC5 project, open its editable JSON in RC6. Existing RC5 project libraries stay with their installations.

## Runtime and release checks

The Windows review workflow builds an unsigned NSIS installer and portable ZIP from a checked-out commit. It installs into isolated folders and exercises Studio startup and a decoded Lantern Current export for both layouts. Review builds are available as GitHub Actions artifacts. The runner exercises the Windows runtime on Windows Server. Smart App Control qualification requires a separate Windows 11 x64 run with Smart App Control on.

Run the following on the Windows build host with Python 3.12, Rustup and the x64 Visual Studio build tools installed. Use a build-only Python environment and a fresh output directory outside the checkout.

```powershell
python -m pip install --require-hashes --only-binary=:all: -r release/requirements-build-windows.txt
.\release\Build-WindowsRelease.ps1 -OutputRoot 'C:\builds\stickloom-review'
.\release\Test-WindowsReview.ps1 -ReleaseRoot 'C:\builds\stickloom-review'
```

For a signed release, install the signed setup and open the signed portable build on the reference Windows 11 system. Use the official download and retain its download markings. Render an MP4 from each build, then verify the installer, uninstaller, prepared runtimes and publisher. Supply the full approved certificate subject.

```powershell
$trust = @{
    Setup = 'C:\downloads\StickLoom-Setup-x64.exe'
    InstallRoot = 'C:\test\StickLoom Studio'
    PortableRoot = 'C:\test\StickLoom Portable'
    PublisherSubject = '<approved certificate subject>'
    RequireSmartAppControl = $true
}
.\release\Check-WindowsSignatures.ps1 @trust
```

The Windows package uses the documented Visual Studio x64 Microsoft.VC145.CRT redistributable files app-locally. Microsoft services centrally installed copies through the system redistributable. StickLoom must refresh and redistribute its own app-local set when an applicable update is released. Setup requires no elevation and makes no system-wide runtime changes.

The RC6 early-access installer is unsigned. The release provides SHA-256 checksums and matching source. Qualification covered a fresh application installation on Windows 11. A fresh Windows image and a physical X270 RC6 retest remain outside this qualification. [RC6 release](https://github.com/StickLoomStudios/stickloom/releases/tag/v0.1.0rc6) · [Microsoft Visual Studio redistribution](https://learn.microsoft.com/en-us/visualstudio/releases/2026/redistribution) · [Windows 10 lifecycle](https://learn.microsoft.com/en-us/lifecycle/products/windows-10-home-and-pro)
