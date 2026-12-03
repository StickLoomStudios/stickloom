[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$OutputRoot,
    [string]$Python = 'python'
)

$ErrorActionPreference = 'Stop'
$source = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).ProviderPath
$stage = Join-Path ([IO.Path]::GetTempPath()) ('stickloom-build-' + [guid]::NewGuid().ToString('N').Substring(0, 12))

function Invoke-Checked {
    param([string]$Executable, [string[]]$Arguments)
    & $Executable @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Executable exited with code $LASTEXITCODE." }
}

function Save-PinnedAsset {
    param([string]$Uri, [string]$Destination, [string]$SHA256)
    $curl = Join-Path $env:SystemRoot 'System32/curl.exe'
    Invoke-Checked $curl @('-q', '--fail', '--silent', '--show-error', '--location', '--retry', '3',
        '--proto', '=https', '--proto-redir', '=https', '--output', $Destination, $Uri)
    if ((Get-FileHash -LiteralPath $Destination).Hash -ne $SHA256) {
        throw "Checksum mismatch for $Destination."
    }
}

if (Test-Path -LiteralPath $OutputRoot) { throw 'Use a new output directory.' }
New-Item -ItemType Directory -Path $stage | Out-Null
$version = Invoke-Checked $Python @('-c', "import sys,tomllib; print(tomllib.load(open(sys.argv[1], 'rb'))['project']['version'])",
    "$source/pyproject.toml")
$pins = Get-Content -LiteralPath "$source/install/dependencies.json" -Raw | ConvertFrom-Json
$pythonArchive = Join-Path $stage 'python.tar.gz'
Save-PinnedAsset $pins.python.url $pythonArchive $pins.python.sha256

$nsisArchive = Join-Path $stage 'nsis.zip'
$nsisUrl = 'https://downloads.sourceforge.net/project/nsis/NSIS%203/3.12/nsis-3.12.zip'
Save-PinnedAsset $nsisUrl $nsisArchive '56581f90db321581c5381193d796fffcf2d24b2f8fed2160a6c6a3baa67f2c4f'
Expand-Archive -LiteralPath $nsisArchive -DestinationPath $stage
$nsis = Join-Path $stage 'nsis-3.12'

$vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio/Installer/vswhere.exe'
$vs = Invoke-Checked $vswhere @('-latest', '-products', '*', '-requires',
    'Microsoft.VisualStudio.Component.VC.Tools.x86.x64', '-property', 'installationPath')
if (-not $vs) { throw 'Visual Studio x64 build tools are required.' }
& "$vs/Common7/Tools/Launch-VsDevShell.ps1" -VsInstallationPath $vs -Arch amd64 -HostArch amd64 -SkipAutomaticLocation -NoLogo
$crt = Get-ChildItem -LiteralPath "$vs/VC/Redist/MSVC" -Directory |
    Where-Object { $_.Name -match '^\d+\.\d+\.\d+(?:\.\d+)?$' } |
    Sort-Object { [version]$_.Name } -Descending |
    ForEach-Object { Join-Path $_.FullName 'x64/Microsoft.VC145.CRT' } |
    Where-Object { Test-Path -LiteralPath $_ -PathType Container } |
    Select-Object -First 1
if (-not $crt) { throw 'The x64 Visual C++ 145 redistribution directory is required.' }

$toolchain = (Select-String -LiteralPath "$source/native/rust-toolchain.toml" -Pattern 'channel = "([^"]+)"').Matches[0].Groups[1].Value
Invoke-Checked rustup @('toolchain', 'install', "$toolchain-x86_64-pc-windows-msvc", '--profile', 'minimal')
$env:CARGO_TARGET_DIR = Join-Path $stage 'cargo-target'
$graphs = @()
foreach ($relative in 'native', 'native/svg-probe') {
    $workspace = Join-Path $source $relative
    $label = Split-Path -Leaf $workspace
    Invoke-Checked cargo @("+$toolchain", 'build', '--release', '--locked', '--manifest-path', "$workspace/Cargo.toml")
    $graph = Join-Path $stage "$label-metadata.json"
    Invoke-Checked cargo @("+$toolchain", 'metadata', '--locked', '--format-version', '1',
        '--filter-platform', 'x86_64-pc-windows-msvc', '--manifest-path', "$workspace/Cargo.toml") |
        Set-Content -LiteralPath $graph -Encoding utf8
    $graphs += @('--graph', $graph, "$workspace/Cargo.lock")
}

$wheelhouse = Join-Path $stage 'wheelhouse'
$wheels = Join-Path $stage 'wheels'
Invoke-Checked $Python @('-m', 'pip', 'download', '--require-hashes', '--only-binary=:all:',
    '--dest', $wheelhouse, '-r', "$source/requirements-release.txt")
Invoke-Checked $Python @('-m', 'build', '--wheel', '--no-isolation', '--outdir', $wheels, $source)
$wheel = Join-Path $wheels "stickloom-$version-py3-none-any.whl"
$baseBom = Join-Path $stage 'python-bom.json'
$components = foreach ($dependency in Get-ChildItem -LiteralPath $wheelhouse -Filter '*.whl' -File) {
    $package, $release, $tags = $dependency.BaseName -split '-', 3
    @{ type = 'library'; name = $package; version = $release; purl = "pkg:pypi/$package@$release" }
}
@{ metadata = @{ component = @{ type = 'application'; name = 'stickloom' } }; components = @($components) } |
    ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $baseBom -Encoding utf8
$inventory = Join-Path $stage 'inventory'
Invoke-Checked $Python (@('-B', "$source/release/native_inventory.py", $baseBom, $inventory,
    '--version', $version) + $graphs)
$native = Join-Path $env:CARGO_TARGET_DIR 'release'
Copy-Item -LiteralPath "$inventory/THIRD_PARTY_LICENSES.zip" -Destination $native

$sourceArchive = Join-Path $stage 'source.zip'
Invoke-Checked git @('-C', $source, 'archive', '--format=zip', '-o', $sourceArchive, 'HEAD')
Invoke-Checked $Python @('-B', "$source/release/package_windows.py", '--python-archive', $pythonArchive,
    '--native', $native, '--crt', $crt, '--wheelhouse', $wheelhouse, '--wheel', $wheel,
    '--nsis', "$nsis/makensis.exe", '--nsis-license', "$nsis/COPYING", '--output', $OutputRoot,
    '--source', $sourceArchive)

# This corresponding source matches the pinned narration stack inherited from RC6.
$narrationSource = 'stickloom-0.1.0rc6-narration-source.zip'
$narrationUrl = "https://github.com/StickLoomStudios/stickloom/releases/download/v0.1.0rc6/$narrationSource"
$narrationHash = '99f9b156f8786b823c8ea667d973a11f9dae8478e3513f3d7f2893df5382afce'
Save-PinnedAsset $narrationUrl (Join-Path $OutputRoot $narrationSource) $narrationHash
"$narrationHash  $narrationSource" | Add-Content -LiteralPath "$OutputRoot/SHA256SUMS" -Encoding ascii
