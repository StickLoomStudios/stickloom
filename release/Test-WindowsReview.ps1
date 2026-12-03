[CmdletBinding()]
param([Parameter(Mandatory)][string]$ReleaseRoot)

$ErrorActionPreference = 'Stop'
$release = (Resolve-Path -LiteralPath $ReleaseRoot).ProviderPath
$scratch = Join-Path ([IO.Path]::GetTempPath()) ('stickloom-smoke-' + [guid]::NewGuid().ToString('N').Substring(0, 10))
$installed = Join-Path $scratch 'Fresh Studio'
$portable = Join-Path $scratch 'Portable Studio'
New-Item -ItemType Directory -Path $scratch | Out-Null

$setup = Join-Path $release 'StickLoom-Setup-x64.exe'
$setupArguments = '/S /ISOLATED="' + $installed + '" /D=' + $installed
$process = Start-Process -FilePath $setup -ArgumentList $setupArguments -WindowStyle Hidden -PassThru -Wait
if ($process.ExitCode -ne 0) { throw "Windows setup exited with code $($process.ExitCode)." }

$archive = @(Get-ChildItem -LiteralPath $release -File -Filter '*-portable-windows-x64.zip')
if ($archive.Count -ne 1) { throw 'Expected one portable ZIP.' }
Expand-Archive -LiteralPath $archive[0].FullName -DestinationPath $portable
$portableDownloads = Join-Path $portable 'Data/cache/downloads'
New-Item -ItemType Directory -Path $portableDownloads -Force | Out-Null
$mediaCache = Join-Path $installed 'Data/cache/downloads/ffmpeg.zip'
Copy-Item -LiteralPath $mediaCache -Destination $portableDownloads

$builds = [ordered]@{ installer = $installed; portable = $portable }
$results = foreach ($build in $builds.GetEnumerator()) {
    $root = $build.Value
    $output = Join-Path $scratch $build.Key
    New-Item -ItemType Directory -Path $output | Out-Null
    $runtime = Join-Path $root 'app/runtime'
    $python = Join-Path $runtime 'python/python.exe'
    $stdout = Join-Path $output 'studio.out'
    $stderr = Join-Path $output 'studio.err'
    $launch = @{
        FilePath = $python
        ArgumentList = '-I -B -m stickloom.windows_app studio "' + $root + '" --no-browser'
        WindowStyle = 'Hidden'
        RedirectStandardOutput = $stdout
        RedirectStandardError = $stderr
    }
    $studio = Start-Process @launch -PassThru
    try {
        $origin = $null
        $deadline = [DateTime]::UtcNow.AddMinutes(2)
        while (-not $origin -and -not $studio.HasExited -and [DateTime]::UtcNow -lt $deadline) {
            $origin = Get-Content -LiteralPath $stdout | Where-Object { $_ -match '^http://127\.0\.0\.1:\d+$' } |
                Select-Object -First 1
            if (-not $origin) { Start-Sleep -Milliseconds 300 }
        }
        if (-not $origin) { throw "Studio failed to start. $(Get-Content -LiteralPath $stderr -Raw)" }
        $page = Invoke-WebRequest -Uri $origin -TimeoutSec 10
        if ($page.StatusCode -ne 200 -or $page.Content -notmatch '<title>StickLoom Studio</title>') {
            throw 'Studio failed its local home-page check.'
        }

        $env:STICKLOOM_FFMPEG = Join-Path $runtime 'media/bin/ffmpeg.exe'
        $env:STICKLOOM_FFPROBE = Join-Path $runtime 'media/bin/ffprobe.exe'
        $env:STICKLOOM_RASTER_NATIVE = Join-Path $runtime 'native/stickloom-svg-probe.exe'
        $project = Join-Path $runtime 'python/Lib/site-packages/stickloom/examples/lantern-current.json'
        $renderDir = Join-Path $output 'render'
        $render = & $python -I -B -m stickloom.cli render $project $renderDir --orientation horizontal --resolution 360p --threads 1 |
            ConvertFrom-Json
        if ($LASTEXITCODE -ne 0 -or $render.frames -ne 399) { throw 'Lantern render did not produce 399 frames.' }
        $film = Join-Path $renderDir 'film.mp4'
        & $env:STICKLOOM_FFMPEG -nostdin -v error -xerror -i $film -f null NUL
        if ($LASTEXITCODE -ne 0) { throw 'The Lantern film did not decode fully.' }
        [pscustomobject]@{ Layout = $build.Key; Frames = $render.frames; SHA256 = (Get-FileHash -LiteralPath $film).Hash }
    } finally {
        if (-not $studio.HasExited) {
            $stop = Join-Path $root 'Data/config/studio-stop'
            New-Item -ItemType File -Path $stop -Force | Out-Null
            if (-not $studio.WaitForExit(10000)) { throw 'Studio did not stop cleanly.' }
        }
    }
}
$results | ConvertTo-Json -Depth 3 | Tee-Object -FilePath "$release/windows-smoke.json"
