# Native Studio on Windows

The Studio workspace pins Laravel Rust 0.1.4, Rust 1.100.1 and the full dependency lockfile. It builds for native Windows MSVC. Laravel serves the existing Studio and has the only HTTP listener. The managed Python runtime handles validated project operations and CLI rendering using a private standard-I/O channel. The existing CLI and Blender and Puck integrations remain in place.

Build from the source root with Rustup, the native x64 Microsoft C++ link tools and the Windows SDK. The following commands use a fresh target outside the checkout.

```powershell
$target = Join-Path ([System.IO.Path]::GetTempPath()) ('stickloom-native-' + [guid]::NewGuid())
$env:CARGO_TARGET_DIR = $target
$vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio/Installer/vswhere.exe'
$vs = & $vswhere -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
if (!$vs) { throw 'Install the x64 Microsoft C++ and Windows SDK build tools first.' }
& "$vs/Common7/Tools/Launch-VsDevShell.ps1" -VsInstallationPath $vs -Arch amd64 -HostArch amd64 -SkipAutomaticLocation -NoLogo
rustup toolchain install 1.100.1-x86_64-pc-windows-msvc --profile minimal
cargo +1.100.1 build --release --locked --manifest-path native/Cargo.toml
cargo +1.100.1 build --release --locked --manifest-path native/svg-probe/Cargo.toml
```

The executable uses port 8779 unless a local positive `STICKLOOM_STUDIO_PORT` is set. The smoke runs on its own loopback port and verifies byte-identical bundled assets, JSON validation, localhost restrictions and normal console shutdown.

```powershell
$telemetry = Join-Path $target 'telemetry-deps'
python -m pip install --target $telemetry psutil==7.2.2
python -B benchmarks/oxide/native_studio_smoke.py "$target/release/stickloom-studio.exe" "$target/smoke" --telemetry-deps $telemetry
```

Point the existing Studio command at the native build while testing the candidate. Its working directory and model flags keep their normal behavior.

```powershell
$env:STICKLOOM_STUDIO_NATIVE = "$target/release/stickloom-studio.exe"
$env:STICKLOOM_RASTER_NATIVE = "$target/release/stickloom-svg-probe.exe"
stickloom studio --workspace FRESH_STUDIO_DIRECTORY --port 0 --open
```

The Windows launcher guards the native process tree with a job object and emits the local Studio URL. The package can also serve Studio through the Python listener when the native executable is absent from its environment. Both paths use the same project validation and renderer.
