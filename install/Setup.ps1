[CmdletBinding()]
param(
    [ValidateSet('Studio','Setup','Doctor','FirstFilm','Repair','Uninstall')]
    [string]$Action = 'Studio',
    [string]$InstallDir = (Join-Path $env:LOCALAPPDATA 'StickLoomRC5BrandCandidate'),
    [switch]$WithBlender,
    [switch]$WithKokoro,
    [switch]$AcceptDownloads,
    [switch]$NoBrowser,
    [ValidateRange(0,65535)][int]$Port = 8836
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
Import-Module (Join-Path $PSHOME 'Modules\Microsoft.PowerShell.Utility\Microsoft.PowerShell.Utility.psd1')
Import-Module (Join-Path $PSHOME 'Modules\Microsoft.PowerShell.Archive\Microsoft.PowerShell.Archive.psd1')
$scheme = 'StickLoom RC5 brand candidate portable runtime v1'
$bundle = (Split-Path -Parent $PSScriptRoot)
$root = [IO.Path]::GetFullPath($InstallDir)
$owner = Join-Path $root '.stickloom-owner'
$runtime = Join-Path $root 'runtime'
$extras = Join-Path $root 'extras'
$workspace = Join-Path $root 'Projects'
$downloads = Join-Path $root 'downloads'
$python = Join-Path $runtime 'python\python.exe'
$env:PYTHONPATH = ''
$env:PYTHONNOUSERSITE = '1'

function Assert-OrdinaryPath([string]$Path) {
    $item = Get-Item -LiteralPath $Path -Force -ErrorAction SilentlyContinue
    if ($item -and ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw "Choose a regular folder. Linked install folder: $Path"
    }
}
function New-ManagedFolder([string]$Path) {
    Assert-OrdinaryPath $Path
    [IO.Directory]::CreateDirectory($Path) | Out-Null
}
function Remove-ManagedTree([string]$Path) {
    if (-not (Test-Path -LiteralPath $Path)) { return }
    $resolved = (Resolve-Path -LiteralPath $Path).ProviderPath
    if (-not $resolved.StartsWith($root.TrimEnd('\') + '\', [StringComparison]::OrdinalIgnoreCase)) {
        throw "Removal target is outside the StickLoom install: $resolved"
    }
    Assert-OrdinaryPath $resolved
    Remove-Item -LiteralPath $resolved -Recurse -Force
}
function Invoke-Checked($Tool, [string[]]$Arguments) {
    & $Tool @Arguments
    if ($LASTEXITCODE -ne 0) { throw "Command failed (exit $LASTEXITCODE): $([IO.Path]::GetFileName($Tool))." }
}
function Test-Digest([string]$Path, [string]$Hash) {
    return (Test-Path -LiteralPath $Path -PathType Leaf) -and ((Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash -eq $Hash)
}
function Get-BundleFile([string]$Relative, [switch]$WithHash) {
    $path = Join-Path $bundle ($Relative.Replace('/','\'))
    Assert-OrdinaryPath $path
    $pattern = '^([0-9A-Fa-f]{64})  ' + [regex]::Escape($Relative) + '$'
    $line = @(Get-Content -LiteralPath "$bundle/SHA256SUMS" | Select-String -Pattern $pattern)
    if ($line.Count -ne 1 -or -not (Test-Digest $path $line[0].Matches[0].Groups[1].Value)) {
        throw "The release file $Relative did not pass verification. Extract a fresh release bundle."
    }
    if ($WithHash) { return [pscustomobject]@{ Path=$path; Hash=$line[0].Matches[0].Groups[1].Value } }
    return $path
}

function Invoke-ArchiveTransfer($Curl, [string[]]$Arguments, [string[]]$Resume, $Partial, $Url) {
    & $Curl @Arguments @Resume --output $Partial $Url
    return $LASTEXITCODE
}
function Get-Archive($Asset) {
    $path = Join-Path $downloads $Asset.file
    $part = "$path.$($Asset.sha256).part"
    Assert-OrdinaryPath $path
    Assert-OrdinaryPath $part
    if (Test-Digest $path $Asset.sha256) { return $path }

    $curl = Join-Path $env:SystemRoot 'System32\curl.exe'
    $arguments = @('-q','--proto','=https','--proto-redir','=https','--fail','--location',
        '--progress-bar','--show-error','--connect-timeout','15','--speed-limit','1024',
        '--speed-time','45','--max-time','180')
    for ($attempt = 1; $attempt -le 4; $attempt++) {
        $bytes = 0
        if (Test-Path -LiteralPath $part -PathType Leaf) {
            $bytes = (Get-Item -LiteralPath $part).Length
        }
        if ($bytes -ge $Asset.bytes) { break }
        Write-Host ('Downloading {0}, attempt {1} of 4 ({2:N1} of {3:N1} MiB saved)' -f
            $Asset.label, $attempt, ($bytes / 1MB), ($Asset.bytes / 1MB))
        $resume = @()
        if ($bytes -gt 0) { $resume = @('--continue-at','-') }
        $transfer = Invoke-ArchiveTransfer $curl $arguments $resume $part $Asset.url
        if ($transfer -eq 0) { break }
        if ($bytes -gt 0 -and $transfer -eq 33) {
            Write-Host 'The provider does not support resuming this request. Starting this download again.'
            Remove-Item -LiteralPath $part -Force
        }
    }
    if (-not (Test-Path -LiteralPath $part -PathType Leaf) -or (Get-Item -LiteralPath $part).Length -lt $Asset.bytes) {
        throw "Download incomplete for $($Asset.label). Open Start-StickLoom again to retry. Partial downloads are kept in $downloads."
    }
    if ((Get-Item -LiteralPath $part).Length -ne $Asset.bytes -or -not (Test-Digest $part $Asset.sha256)) {
        Remove-Item -LiteralPath $part -Force
        throw "Download verification failed for $($Asset.label). Open Start-StickLoom again to download a fresh copy."
    }
    Move-Item -LiteralPath $part -Destination $path -Force
    return $path
}
function Get-ExternalPair {
    $encoder = Get-Command ffmpeg.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    $probe = Get-Command ffprobe.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not ($encoder -and $probe) -or (Split-Path $encoder.Source) -ne (Split-Path $probe.Source)) { return }
    $decoders = & $encoder.Source -hide_banner -decoders 2>$null | Out-String
    if ($LASTEXITCODE -ne 0) { return }
    $encoders = & $encoder.Source -hide_banner -encoders 2>$null | Out-String
    if ($LASTEXITCODE -eq 0 -and $decoders.Contains('librsvg') -and $encoders.Contains('libx264') -and $encoders.Contains(' AAC ')) {
        Write-Host "Using FFmpeg and FFprobe from $(Split-Path $encoder.Source)." -ForegroundColor DarkCyan
        return @($encoder.Source, $probe.Source)
    }
}

if (-not [Environment]::Is64BitOperatingSystem -or $env:PROCESSOR_ARCHITECTURE -ne 'AMD64') {
    throw 'This guided package requires x64 Windows. See the manual install guide.'
}
if ($root -eq [IO.Path]::GetPathRoot($root)) { throw 'Choose a dedicated StickLoom folder below the drive root.' }
Assert-OrdinaryPath $root
if (-not (Test-Path -LiteralPath $owner -PathType Leaf)) {
    if ($Action -eq 'Uninstall') { throw 'Select a folder created by StickLoom setup.' }
    if ((Test-Path -LiteralPath $root) -and @(Get-ChildItem -LiteralPath $root -Force).Count) {
        throw 'Choose an empty install folder or a folder created by StickLoom setup.'
    }
    New-ManagedFolder $root
    [IO.File]::WriteAllText($owner, $scheme)
}
Assert-OrdinaryPath $owner
if ([IO.File]::ReadAllText($owner) -ne $scheme) { throw 'This is not a StickLoom installation folder.' }

$lockfile = Join-Path $root '.setup.lock'
Assert-OrdinaryPath $lockfile
$lock = [IO.File]::Open($lockfile, 'OpenOrCreate', 'ReadWrite', 'None')
try {
    foreach ($folder in @($runtime, $extras, $downloads, $workspace)) { Assert-OrdinaryPath $folder }
    if ($Action -eq 'Uninstall') {
        foreach ($folder in @($runtime, $extras, $downloads)) { Remove-ManagedTree $folder }
        Write-Host "Removed managed runtime, optional downloads and download cache. Projects remain in $workspace."
        return
    }

    $pins = Get-Content -Raw -LiteralPath (Get-BundleFile 'install/dependencies.json') | ConvertFrom-Json
    $wheel = @(Get-ChildItem -LiteralPath $bundle -Filter 'stickloom-*-py3-none-any.whl' -File)
    if ($wheel.Count -ne 1) { throw 'Extract the complete StickLoom release bundle beside this launcher.' }
    $wheelPath = Get-BundleFile $wheel[0].Name
    $requirements = Get-BundleFile 'requirements-release.txt'
    $fingerprint = (Get-FileHash -LiteralPath $wheelPath -Algorithm SHA256).Hash
    $nativeFiles = [ordered]@{}
    $nativeHashes = [ordered]@{}
    $nativePayload = Join-Path $bundle 'windows-native'
    Assert-OrdinaryPath $nativePayload
    $nativeManifest = Select-String -LiteralPath "$bundle/SHA256SUMS" -Pattern '^[0-9A-Fa-f]{64}  windows-native/' -Quiet
    if ($nativeManifest -or (Test-Path -LiteralPath $nativePayload -PathType Container)) {
        foreach ($name in @('stickloom-studio.exe','stickloom-svg-probe.exe','THIRD_PARTY_LICENSES.zip')) {
            $file = Get-BundleFile "windows-native/$name" -WithHash
            $nativeFiles[$name] = $file.Path
            $nativeHashes[$name] = $file.Hash
        }
    }
    $receipt = Join-Path $runtime 'install.json'
    $installed = $null
    if (Test-Path -LiteralPath $receipt -PathType Leaf) {
        try { $installed = Get-Content -Raw -LiteralPath $receipt | ConvertFrom-Json } catch {}
    }
    $useExternal = Get-ExternalPair
    $managedPair = @((Join-Path $runtime 'media\bin\ffmpeg.exe'), (Join-Path $runtime 'media\bin\ffprobe.exe'))
    $hasManagedPair = (Test-Path -LiteralPath $managedPair[0] -PathType Leaf) -and (Test-Path -LiteralPath $managedPair[1] -PathType Leaf)
    $nativeReady = $true
    $nativeRuntime = Join-Path $runtime 'native'
    Assert-OrdinaryPath $nativeRuntime
    foreach ($name in $nativeFiles.Keys) {
        $nativePath = Join-Path $nativeRuntime $name
        Assert-OrdinaryPath $nativePath
        if ($installed.native.$name -ne $nativeHashes[$name] -or -not (Test-Digest $nativePath $nativeHashes[$name])) {
            $nativeReady = $false
        }
    }
    if ($nativeFiles.Count) {
        $nativeCrt = Join-Path $nativeRuntime 'vcruntime140.dll'
        $pythonCrt = Join-Path (Split-Path $python) 'vcruntime140.dll'
        Assert-OrdinaryPath $nativeCrt
        Assert-OrdinaryPath $pythonCrt
        if (-not $installed.nativeCrt -or -not (Test-Digest $nativeCrt $installed.nativeCrt) -or
            -not (Test-Digest $pythonCrt $installed.nativeCrt)) { $nativeReady = $false }
    }
    $setup = $Action -eq 'Repair' -or $installed.wheel -ne $fingerprint -or -not (Test-Path -LiteralPath $python) -or (-not $useExternal -and -not $hasManagedPair) -or -not $nativeReady
    $blenderExe = Join-Path $extras 'blender\blender.exe'
    $modelFolder = Join-Path $extras 'kokoro'
    $needBlender = $WithBlender -and (-not (Test-Path -LiteralPath $blenderExe -PathType Leaf) -or $Action -eq 'Repair')
    $needKokoro = $WithKokoro -and (-not (Test-Digest (Join-Path $modelFolder $pins.model.file) $pins.model.sha256) -or
        -not (Test-Digest (Join-Path $modelFolder $pins.voices.file) $pins.voices.sha256))
    $wanted = @()
    if ($setup) {
        $wanted += $pins.python
        if (-not $useExternal) { $wanted += $pins.ffmpeg }
    }
    if ($needBlender) { $wanted += $pins.blender }
    if ($needKokoro) { $wanted += @($pins.model, $pins.voices) }
    if ($wanted.Count) {
        Write-Host "StickLoom setup will install in $root without administrator access."
        foreach ($asset in $wanted) {
            $source = ([uri]$asset.url).Host
            Write-Host ('  {0:N1} MiB  {1}  [{2}]' -f ($asset.bytes / 1MB), $asset.label, $source)
        }
        if ($setup) { Write-Host '  Up to approximately 100 MiB of hash-locked Python dependencies from PyPI (various licenses).' }
        Write-Host 'Local archives that match the release hashes are reused.'
        if (-not $AcceptDownloads -and (Read-Host 'Allow these downloads? [y/N]') -notmatch '^(y|yes)$') {
            Write-Host 'No downloads were started. Run the launcher again to continue.'
            return
        }
    }
    New-ManagedFolder $downloads
    New-ManagedFolder $extras
    New-ManagedFolder $workspace
    if ($setup) {
        $stage = Join-Path $root ('.setup-' + [guid]::NewGuid().ToString('N'))
        $retired = $stage + '-previous'
        New-ManagedFolder $stage
        try {
            $tar = Join-Path $env:SystemRoot 'System32\tar.exe'
            Invoke-Checked $tar @('-xf', (Get-Archive $pins.python), '-C', $stage)
            $stagePython = Join-Path $stage 'python\python.exe'
            if (-not $useExternal) {
                Expand-Archive -LiteralPath (Get-Archive $pins.ffmpeg) -DestinationPath "$stage/ffmpeg-expanded"
                $content = @(Get-ChildItem -LiteralPath "$stage/ffmpeg-expanded" -Directory)
                if ($content.Count -ne 1 -or -not (Test-Path -LiteralPath "$($content[0].FullName)/bin/ffmpeg.exe")) {
                    throw 'Unexpected FFmpeg archive layout.'
                }
                Move-Item -LiteralPath $content[0].FullName -Destination "$stage/media"
                Remove-ManagedTree "$stage/ffmpeg-expanded"
                $env:STICKLOOM_FFMPEG = Join-Path $stage 'media\bin\ffmpeg.exe'
                $env:STICKLOOM_FFPROBE = Join-Path $stage 'media\bin\ffprobe.exe'
            } else {
                $env:STICKLOOM_FFMPEG, $env:STICKLOOM_FFPROBE = $useExternal
            }
            Write-Host 'Installing locked Python dependencies...'
            $pip = @('-I','-m','pip','--isolated','--disable-pip-version-check','install',
                '--no-warn-script-location','--timeout','20','--retries','4','--resume-retries','5')
            Invoke-Checked $stagePython ($pip + @('--index-url','https://pypi.org/simple','--only-binary=:all:','--require-hashes','-r',$requirements))
            Invoke-Checked $stagePython ($pip + @('--no-deps','--no-index',$wheelPath))
            Invoke-Checked $stagePython @('-I','-m','stickloom.cli','doctor')
            $nativeCrtHash = $null
            if ($nativeFiles.Count) {
                $stageNative = Join-Path $stage 'native'
                New-ManagedFolder $stageNative
                foreach ($name in $nativeFiles.Keys) {
                    $destination = Join-Path $stageNative $name
                    Copy-Item -LiteralPath $nativeFiles[$name] -Destination $destination
                    if (-not (Test-Digest $destination $nativeHashes[$name])) { throw "Native binary did not pass verification: $name" }
                }
                $stageCrt = Join-Path (Split-Path $stagePython) 'vcruntime140.dll'
                $nativeCrtHash = (Get-FileHash -LiteralPath $stageCrt -Algorithm SHA256).Hash
                Copy-Item -LiteralPath $stageCrt -Destination (Join-Path $stageNative 'vcruntime140.dll')
            }
            @{wheel=$fingerprint; native=$nativeHashes; nativeCrt=$nativeCrtHash} | ConvertTo-Json | Set-Content -LiteralPath "$stage/install.json" -Encoding UTF8
            if (Test-Path -LiteralPath $runtime) { Move-Item -LiteralPath $runtime -Destination $retired }
            try { Move-Item -LiteralPath $stage -Destination $runtime }
            catch {
                if (Test-Path -LiteralPath $retired) { Move-Item -LiteralPath $retired -Destination $runtime }
                throw
            }
            Remove-ManagedTree $retired
        } finally {
            Remove-ManagedTree $stage
        }
    }
    if ($needBlender) {
        $stage = Join-Path $extras ('.blender-' + [guid]::NewGuid().ToString('N'))
        Assert-OrdinaryPath (Join-Path $extras 'blender')
        try {
            Expand-Archive -LiteralPath (Get-Archive $pins.blender) -DestinationPath $stage
            $content = @(Get-ChildItem -LiteralPath $stage -Directory)
            if ($content.Count -ne 1 -or -not (Test-Path -LiteralPath "$($content[0].FullName)/blender.exe")) {
                throw 'Unexpected Blender archive layout.'
            }
            Remove-ManagedTree (Join-Path $extras 'blender')
            Move-Item -LiteralPath $content[0].FullName -Destination (Join-Path $extras 'blender')
        } finally { Remove-ManagedTree $stage }
    }
    if ($needKokoro) {
        New-ManagedFolder $modelFolder
        foreach ($asset in @($pins.model, $pins.voices)) {
            $modelPath = Join-Path $modelFolder $asset.file
            Assert-OrdinaryPath $modelPath
            Copy-Item -LiteralPath (Get-Archive $asset) -Destination $modelPath -Force
        }
    }
} finally {
    $lock.Dispose()
}

if ($useExternal) { $env:STICKLOOM_FFMPEG, $env:STICKLOOM_FFPROBE = $useExternal }
else { $env:STICKLOOM_FFMPEG, $env:STICKLOOM_FFPROBE = $managedPair }
if (Test-Path -LiteralPath $blenderExe -PathType Leaf) { $env:STICKLOOM_BLENDER = $blenderExe }
if ($nativeFiles.Count) {
    $env:STICKLOOM_STUDIO_NATIVE = Join-Path $nativeRuntime 'stickloom-studio.exe'
    $env:STICKLOOM_RASTER_NATIVE = Join-Path $nativeRuntime 'stickloom-svg-probe.exe'
}
$cli = @('-I','-m','stickloom.cli')
switch ($Action) {
    { $_ -in @('Doctor','Repair','Setup') } {
        Invoke-Checked $python ($cli + @('doctor'))
        Write-Host "Open Studio with Start-StickLoom.cmd. Managed projects: $workspace"
    }
    'Studio' {
        $settings = @('studio','--workspace',(Join-Path $workspace 'Studio'),'--port',"$Port")
        if (-not $NoBrowser) { $settings += '--open' }
        if (Test-Path -LiteralPath (Join-Path $modelFolder $pins.model.file) -PathType Leaf) {
            $settings += @('--models',$modelFolder)
        }
        Invoke-Checked $python ($cli + $settings)
    }
    'FirstFilm' {
        $film = Join-Path $workspace ('First film ' + (Get-Date -Format 'yyyy-MM-dd HHmmss') + ' ' + [guid]::NewGuid().ToString('N').Substring(0,6))
        New-ManagedFolder $film
        $project = Join-Path $film 'project.json'
        Invoke-Checked $python ($cli + @('example','full-canvas-reference',$project))
        Invoke-Checked $python ($cli + @('render',$project,(Join-Path $film 'Export'),'--resolution','360p'))
        $video = Join-Path $film 'Export\film.mp4'
        Write-Host "Video: $video"
        if (-not $NoBrowser) { Start-Process -FilePath $video }
    }
}
