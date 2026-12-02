
[CmdletBinding()]
param([string]$Workspace = (Join-Path $env:LOCALAPPDATA 'StickLoomRC5BrandFounder'))

$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms
$bundle = Split-Path -Parent $PSScriptRoot
$root = [IO.Path]::GetFullPath($Workspace)
$app = Join-Path $root 'application'
$owner = Join-Path $root '.rc5-workspace'
$signature = 'StickLoom RC5 brand isolated founder workspace'
$chrome = @('ProgramFiles','ProgramFilesX86') | ForEach-Object {
    Join-Path ([Environment]::GetFolderPath($_)) 'Google\Chrome\Application\chrome.exe'
} | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } | Select-Object -First 1

function Ordinary([string]$Path) {
    $item = Get-Item -LiteralPath $Path -Force
    if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Linked path in the test workspace: $Path" }
}

function Ask([string]$Text, [Windows.Forms.MessageBoxButtons]$Buttons = 'OK') {
    return [Windows.Forms.MessageBox]::Show($Text,'StickLoom RC5 brand candidate',$Buttons)
}

$lock = $null
$exitCode = 0
try {
    if (!$chrome) { throw 'The candidate needs Chrome to open a separate browser profile.' }
    if ($root -eq [IO.Path]::GetPathRoot($root)) { throw 'Choose a dedicated folder below the drive root.' }
    if (Test-Path -LiteralPath $root) {
        Ordinary $root
        if (!(Test-Path -LiteralPath $owner -PathType Leaf)) { throw 'Choose a new candidate folder.' }
        Ordinary $owner
        if ((Get-Content -LiteralPath $owner -Raw) -cne $signature) { throw 'The selected folder belongs to another setup.' }
    } else {
        [IO.Directory]::CreateDirectory($root) | Out-Null
        [IO.File]::WriteAllText($owner,$signature)
    }
    foreach ($name in @('browser','browser\Default','profile','profile\local','profile\roaming',
            'temporary','cache','configuration','logs','exports')) {
        $folder = Join-Path $root $name
        [IO.Directory]::CreateDirectory($folder) | Out-Null
        Ordinary $folder
    }
    $lockPath = Join-Path $root '.launch.lock'
    if (Test-Path -LiteralPath $lockPath) { Ordinary $lockPath }
    $lock = [IO.File]::Open($lockPath,'OpenOrCreate','ReadWrite','None')

    foreach ($key in @('HKCU:\Software\Policies\Google\Chrome','HKLM:\Software\Policies\Google\Chrome',
            'HKLM:\Software\WOW6432Node\Policies\Google\Chrome')) {
        $policy = Get-Item -LiteralPath $key -ErrorAction SilentlyContinue
        if ($policy -and ($policy.Property -contains 'UserDataDir' -or $policy.Property -contains 'DownloadDirectory')) {
            throw 'A Chrome policy overrides the separate profile or export folder.'
        }
    }
    $browser = Join-Path $root 'browser'
    $exports = Join-Path $root 'exports'
    $preferences = Join-Path $root 'browser\Default\Preferences'
    if (!(Test-Path -LiteralPath $preferences)) {
        $values = @{download=@{default_directory=$exports;directory_upgrade=$true;prompt_for_download=$false}}
        [IO.File]::WriteAllText($preferences,($values | ConvertTo-Json -Depth 3))
    }
    Ordinary $preferences
    $prefs = Get-Content -LiteralPath $preferences -Raw | ConvertFrom-Json
    if ($prefs.download.default_directory -ne $exports) { throw 'The separate Chrome profile must use the candidate export folder.' }

    foreach ($entry in @(Get-ChildItem Env: | Where-Object { $_.Name -match '^(STICKLOOM_|PYTHON|PIP_|BLENDER_|FONTCONFIG_|FFMPEG_)' })) {
        [Environment]::SetEnvironmentVariable($entry.Name,$null,'Process')
    }
    $windows = [Environment]::GetFolderPath('Windows')
    $env:PATH = (Join-Path $windows 'System32') + ';' + $windows
    $env:USERPROFILE = Join-Path $root 'profile'
    $env:LOCALAPPDATA = Join-Path $root 'profile\local'
    $env:APPDATA = Join-Path $root 'profile\roaming'
    $env:CURL_HOME = $env:USERPROFILE
    $env:TEMP = Join-Path $root 'temporary'
    $env:TMP = $env:TEMP
    $env:PIP_CONFIG_FILE = Join-Path $root 'configuration\pip.ini'
    $pipCache = Join-Path $root 'cache\pip'
    $machinePip = Join-Path ([Environment]::GetFolderPath('CommonApplicationData')) 'pip\pip.ini'
    if (Test-Path -LiteralPath $machinePip) { throw 'A shared pip configuration is active on this machine.' }
    if (Test-Path -LiteralPath $env:PIP_CONFIG_FILE) { Ordinary $env:PIP_CONFIG_FILE }
    @('[global]', "cache-dir = $pipCache") | Set-Content -LiteralPath $env:PIP_CONFIG_FILE -Encoding ascii

    $native = Join-Path $app 'runtime\native\stickloom-studio.exe'
    if (!(Test-Path -LiteralPath $native -PathType Leaf)) {
        $approved = Ask "Install the unpublished candidate in $root? Required downloads total up to approximately 210 MiB." 'YesNo'
        if ($approved -ne 'Yes') { return }
        $launch = Join-Path $bundle 'Start-StickLoom.cmd'
        & $launch -Action Setup -InstallDir $app -NoBrowser -AcceptDownloads
        if ($LASTEXITCODE -ne 0) { throw 'Setup stopped. Open the candidate launcher again to retry the saved downloads.' }
    }
    $ports = @(Get-NetTCPConnection -State Listen -ErrorAction Stop).LocalPort
    $port = @(8836,8837,8838 | Where-Object { $_ -notin $ports } | Select-Object -First 1)[0]
    if (!$port) { throw 'The ports reserved for this candidate are occupied.' }
    $origin = "http://127.0.0.1:$port/"
    $start = @{
        FilePath=(Join-Path $windows 'System32\cmd.exe')
        ArgumentList=@('/d','/c','Start-StickLoom.cmd','-Action','Studio','-InstallDir',
            ('"' + $app + '"'),'-NoBrowser','-Port',$port)
        WorkingDirectory=$bundle
        WindowStyle='Hidden'
        RedirectStandardOutput=(Join-Path $root 'logs\studio.log')
        RedirectStandardError=(Join-Path $root 'logs\studio-errors.log')
        PassThru=$true
    }
    $process = Start-Process @start
    for ($attempt = 0; $attempt -lt 50 -and !$process.HasExited; $attempt++) {
        $server = Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue
        if ($server -and $server.LocalAddress -eq '127.0.0.1') {
            $backend = Get-CimInstance Win32_Process -Filter "ProcessId=$($server.OwningProcess)"
            if ($backend.ExecutablePath -ne $native) { throw 'The port belongs to a different application.' }
            Start-Process -FilePath $chrome -ArgumentList @('--user-data-dir="' + $browser + '"',
                '--no-first-run','--no-default-browser-check','--disable-extensions','--new-window',$origin)
            Write-Host "StickLoom RC5 is running at $origin. Keep this window open while you use Studio."
            $process.WaitForExit()
            return
        }
        Start-Sleep -Milliseconds 250
    }
    throw 'The candidate could not start. Check its Studio logs.'
} catch {
    [void](Ask $_.Exception.Message)
    $exitCode = 1
} finally {
    if ($lock) { $lock.Dispose() }
}
exit $exitCode
