# Run against the final setup, fresh install and prepared portable build on reference Windows.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Setup,
    [Parameter(Mandatory)][string]$InstallRoot,
    [string]$PortableRoot,
    [string]$PublisherSubject,
    [switch]$RequireSmartAppControl,
    [switch]$ReportOnly
)

$ErrorActionPreference = 'Stop'
if (-not $ReportOnly -and -not $PublisherSubject) {
    throw 'Supply the approved certificate subject with -PublisherSubject.'
}

$installed = (Get-Item -LiteralPath $InstallRoot).FullName
$firstParty = @(
    (Get-Item -LiteralPath $Setup).FullName
    (Join-Path $installed 'Uninstall.exe')
)
$roots = @($installed)
if ($PortableRoot) {
    $portable = (Get-Item -LiteralPath $PortableRoot).FullName
    if ($portable -eq $installed) {
        throw 'Use separate locations for the installed and portable builds.'
    }
    $roots += $portable
    $firstParty += Join-Path $portable 'StickLoom Studio.exe'
}

$requiredRuntime = @()
$payload = @()
foreach ($root in $roots) {
    $app = Join-Path $root 'app'
    $firstParty += @(
        (Join-Path $app 'StickLoom Studio.exe')
        (Join-Path $app 'runtime\native\stickloom-studio.exe')
        (Join-Path $app 'runtime\native\stickloom-svg-probe.exe')
    )
    $requiredRuntime += @(
        (Join-Path $app 'runtime\python\python.exe')
        (Join-Path $app 'runtime\python\pythonw.exe')
        (Join-Path $app 'runtime\media\bin\ffmpeg.exe')
        (Join-Path $app 'runtime\media\bin\ffprobe.exe')
    )
    if (Test-Path -LiteralPath $app -PathType Container) {
        $payload += Get-ChildItem -LiteralPath $app -Recurse -File |
            Where-Object Extension -in '.exe', '.dll', '.pyd' |
            Select-Object -ExpandProperty FullName
    }
}
$files = @($firstParty + $requiredRuntime + $payload | Sort-Object -Unique)
$checks = foreach ($file in $files) {
    $state = 'Missing'
    $subject = $null
    $timestamped = $false
    if (Test-Path -LiteralPath $file -PathType Leaf) {
        $signature = Get-AuthenticodeSignature -LiteralPath $file
        $state = [string]$signature.Status
        $subject = $signature.SignerCertificate.Subject
        $timestamped = $null -ne $signature.TimeStamperCertificate
    }
    $owned = $file -in $firstParty
    $passed = $state -eq 'Valid' -and (-not $owned -or ($timestamped -and $subject -eq $PublisherSubject))
    [pscustomobject]@{
        Path = $file
        FirstParty = $owned
        Status = $state
        Publisher = $subject
        Timestamped = $timestamped
        Passed = $passed
    }
}
$failures = @($checks | Where-Object { -not $_.Passed })
$smartAppControl = $null
if ($RequireSmartAppControl -and (Get-Command Get-MpComputerStatus -ErrorAction SilentlyContinue)) {
    $state = (Get-MpComputerStatus -ErrorAction SilentlyContinue).SmartAppControlState
    if ($state) { $smartAppControl = [string]$state }
}
$policyPassed = -not $RequireSmartAppControl -or $smartAppControl -eq 'On'
$ready = $policyPassed -and $failures.Count -eq 0
[pscustomobject]@{
    Ready = $ready
    SmartAppControlRequired = [bool]$RequireSmartAppControl
    SmartAppControl = $smartAppControl
    PolicyPassed = $policyPassed
    Checked = $checks.Count
    Failed = $failures.Count
    Files = $checks
} | ConvertTo-Json -Depth 4
if (-not $ready -and -not $ReportOnly) { exit 1 }
