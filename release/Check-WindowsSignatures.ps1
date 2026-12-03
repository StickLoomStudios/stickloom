# Run against the final setup file and a fresh install on a reference Windows machine.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Setup,
    [Parameter(Mandatory)][string]$InstallRoot,
    [string]$PublisherSubject,
    [switch]$ReportOnly
)

$ErrorActionPreference = 'Stop'
if (-not $ReportOnly -and -not $PublisherSubject) {
    throw 'Supply the approved certificate subject with -PublisherSubject.'
}

$root = (Get-Item -LiteralPath $InstallRoot).FullName
$app = Join-Path $root 'app'
$firstParty = @(
    (Get-Item -LiteralPath $Setup).FullName
    (Join-Path $root 'Uninstall.exe')
    (Join-Path $app 'StickLoom Studio.exe')
    (Join-Path $app 'runtime\native\stickloom-studio.exe')
    (Join-Path $app 'runtime\native\stickloom-svg-probe.exe')
)
$requiredRuntime = @(
    (Join-Path $app 'runtime\python\python.exe')
    (Join-Path $app 'runtime\python\pythonw.exe')
    (Join-Path $app 'runtime\media\bin\ffmpeg.exe')
    (Join-Path $app 'runtime\media\bin\ffprobe.exe')
)
$payload = @(if (Test-Path -LiteralPath $app -PathType Container) {
    Get-ChildItem -LiteralPath $app -Recurse -File | Where-Object Extension -in '.exe', '.dll', '.pyd' |
        Select-Object -ExpandProperty FullName
})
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
[pscustomobject]@{
    Ready = $failures.Count -eq 0
    Checked = $checks.Count
    Failed = $failures.Count
    Files = $checks
} | ConvertTo-Json -Depth 4
if ($failures.Count -and -not $ReportOnly) { exit 1 }
