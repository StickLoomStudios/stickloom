
param([Parameter(Mandatory=$true)][string]$Workspace)
$ErrorActionPreference = 'Stop'
$downloads = [IO.Path]::GetFullPath($Workspace)
if (Test-Path -LiteralPath $downloads) { throw 'Choose a new empty workspace.' }
[IO.Directory]::CreateDirectory($downloads) | Out-Null

$installer = Join-Path (Split-Path -Parent $PSScriptRoot) 'install\Setup.ps1'
$tokens = $null
$errors = $null
$tree = [System.Management.Automation.Language.Parser]::ParseFile($installer,[ref]$tokens,[ref]$errors)
if ($errors.Count) { throw 'Installer could not be parsed.' }
$functions = $tree.FindAll({
    param($node)
    $node -is [System.Management.Automation.Language.FunctionDefinitionAst] -and
        $node.Name -in 'Get-Archive','Test-Digest','Assert-OrdinaryPath'
},$true)
foreach ($item in $functions) { . ([scriptblock]::Create($item.Extent.Text)) }

$complete = [Text.Encoding]::ASCII.GetBytes('directed test bytes')
$known = Join-Path $downloads 'complete.txt'
[IO.File]::WriteAllBytes($known,$complete)
$digest = (Get-FileHash -LiteralPath $known -Algorithm SHA256).Hash

function New-Asset([string]$File) {
    [pscustomobject]@{ file=$File; label=$File; sha256=$digest; bytes=$complete.Length; url='https://example.invalid/archive' }
}

function Invoke-ArchiveTransfer($Curl, [string[]]$Arguments, [string[]]$Resume, $Partial, $Url) {
    $script:calls++
    $script:resumes.Add(($Resume -contains '--continue-at'))
    switch ($script:mode) {
        partial {
            if ($script:calls -eq 1) {
                [IO.File]::WriteAllBytes($Partial,[byte[]]($complete[0..5]))
                return 28
            }
        }
        noRange {
            if ($script:calls -eq 1) { return 33 }
        }
        invalid {
            [IO.File]::WriteAllBytes($Partial,[byte[]]::new($complete.Length))
            return 0
        }
        stalled {
            return 28
        }
    }
    [IO.File]::WriteAllBytes($Partial,$complete)
    return 0
}

function Scenario($Name) {
    $script:mode = $Name
    $script:calls = 0
    $script:resumes = [Collections.Generic.List[bool]]::new()
    New-Asset "$Name.zip"
}

$asset = Scenario partial
$target = Get-Archive $asset
if (-not (Test-Digest $target $digest) -or $calls -ne 2 -or $resumes[0] -or -not $resumes[1]) {
    throw 'The second attempt must resume the first transfer and verify the completed asset.'
}
$target = Get-Archive $asset
if ($calls -ne 2) { throw 'A valid archive should be reused.' }

$asset = Scenario noRange
$part = Join-Path $downloads "$($asset.file).$digest.part"
[IO.File]::WriteAllBytes($part,[byte[]]($complete[0..5]))
$target = Get-Archive $asset
if (-not (Test-Digest $target $digest) -or $calls -ne 2 -or -not $resumes[0] -or $resumes[1]) {
    throw 'A provider rejecting ranges needs a clean transfer.'
}

$asset = Scenario stalled
$part = Join-Path $downloads "$($asset.file).$digest.part"
[IO.File]::WriteAllBytes($part,[byte[]]($complete[0..5]))
try { Get-Archive $asset; throw 'Expected interrupted download.' }
catch { if ($_.Exception.Message -notlike 'Download incomplete*') { throw } }
if ($calls -ne 4 -or (Get-Item -LiteralPath $part).Length -ne 6) {
    throw 'The failed attempt must retain partial bytes for the next launcher run.'
}
$script:mode = 'full'
$target = Get-Archive $asset
if (-not (Test-Digest $target $digest) -or -not $resumes[4]) { throw 'Rerun did not resume.' }

$asset = Scenario invalid
try { Get-Archive $asset; throw 'Expected hash verification failure.' }
catch { if ($_.Exception.Message -notlike 'Download verification failed*') { throw } }
if ((Test-Path -LiteralPath (Join-Path $downloads $asset.file)) -or
    (Test-Path -LiteralPath (Join-Path $downloads "$($asset.file).$digest.part"))) {
    throw 'A failed integrity check must never produce a usable archive.'
}

Write-Output 'Installer regression passed: resume, reuse, range rejection, stalled rerun and hash rejection.'
