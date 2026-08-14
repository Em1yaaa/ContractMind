Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Get-ContractMindRoot {
    $root = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
    if (-not $root.StartsWith('D:\', [System.StringComparison]::OrdinalIgnoreCase)) {
        throw "ContractMind must run from the D drive. Resolved root: $root"
    }
    return $root.TrimEnd('\')
}

function Import-ContractMindEnv {
    param([string]$Root = (Get-ContractMindRoot))
    $path = Join-Path $Root '.env'
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
        throw "Missing $path. Copy .env.example to .env and fill it manually."
    }
    foreach ($line in [System.IO.File]::ReadAllLines($path)) {
        $trimmed = $line.Trim()
        if (-not $trimmed -or $trimmed.StartsWith('#') -or $trimmed -notmatch '^[A-Za-z_][A-Za-z0-9_]*=') { continue }
        $separator = $trimmed.IndexOf('=')
        $name = $trimmed.Substring(0, $separator)
        $value = $trimmed.Substring($separator + 1)
        if ($value.Length -ge 2 -and (($value.StartsWith('"') -and $value.EndsWith('"')) -or ($value.StartsWith("'") -and $value.EndsWith("'")))) {
            $value = $value.Substring(1, $value.Length - 2)
        }
        [Environment]::SetEnvironmentVariable($name, $value, 'Process')
    }
}

function Set-ContractMindProcessPaths {
    param([string]$Root = (Get-ContractMindRoot))
    $runtime = Join-Path $Root '.runtime'
    $paths = @{
        Temp = Join-Path $runtime 'temp'
        Logs = Join-Path $runtime 'logs'
        Pip = Join-Path $runtime 'cache\pip'
        Paddle = Join-Path $runtime 'cache\paddle'
        Npm = Join-Path $runtime 'cache\npm'
        Python = Join-Path $runtime 'cache\python'
        MavenTemp = Join-Path $runtime 'cache\maven-temp'
    }
    foreach ($path in $paths.Values) { [System.IO.Directory]::CreateDirectory($path) | Out-Null }
    $env:TEMP = $paths.Temp
    $env:TMP = $paths.Temp
    $env:PIP_CACHE_DIR = $paths.Pip
    $env:PADDLE_HOME = $paths.Paddle
    $env:PYTHONPYCACHEPREFIX = $paths.Python
    $env:npm_config_cache = $paths.Npm
    $tmpOption = "-Djava.io.tmpdir=$($paths.MavenTemp)"
    if ($env:MAVEN_OPTS -notlike "*$tmpOption*") { $env:MAVEN_OPTS = (($env:MAVEN_OPTS, $tmpOption) -join ' ').Trim() }
    return $paths
}

function Get-ListeningProcess {
    param([Parameter(Mandatory)][int]$Port)
    $connection = Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $connection) { return $null }
    $process = Get-CimInstance Win32_Process -Filter "ProcessId=$($connection.OwningProcess)" -ErrorAction SilentlyContinue
    [pscustomobject]@{
        Port = $Port
        ProcessId = $connection.OwningProcess
        Name = if ($process) { $process.Name } else { 'unknown' }
        ExecutablePath = if ($process) { $process.ExecutablePath } else { $null }
    }
}

function Assert-PortAvailable {
    param([Parameter(Mandatory)][int]$Port, [string]$Purpose)
    $owner = Get-ListeningProcess -Port $Port
    if ($owner) {
        $path = if ($owner.ExecutablePath) { $owner.ExecutablePath } else { '(path unavailable)' }
        throw "Port $Port ($Purpose) is occupied by PID $($owner.ProcessId), process $($owner.Name), path $path. No process was stopped."
    }
}

function Get-PidRegistryPath { Join-Path (Get-ContractMindRoot) '.runtime\pids.json' }

function Read-PidRegistry {
    $path = Get-PidRegistryPath
    if (-not (Test-Path -LiteralPath $path)) { return @() }
    $value = Get-Content -LiteralPath $path -Raw -Encoding utf8 | ConvertFrom-Json
    return @($value)
}

function Save-ProjectPid {
    param([Parameter(Mandatory)][string]$Component, [Parameter(Mandatory)][System.Diagnostics.Process]$Process)
    $root = Get-ContractMindRoot
    $entries = @(Read-PidRegistry | Where-Object { $_.component -ne $Component })
    $entries += [pscustomobject]@{
        component = $Component
        pid = $Process.Id
        startedAtUtc = $Process.StartTime.ToUniversalTime().ToString('O')
        executablePath = $Process.MainModule.FileName
        projectRoot = $root
    }
    $path = Get-PidRegistryPath
    [System.IO.Directory]::CreateDirectory((Split-Path $path -Parent)) | Out-Null
    $entries | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $path -Encoding utf8
}

function Remove-ProjectPid {
    param([Parameter(Mandatory)][string]$Component)
    $path = Get-PidRegistryPath
    $entries = @(Read-PidRegistry | Where-Object { $_.component -ne $Component })
    if ($entries.Count -eq 0) {
        Remove-Item -LiteralPath $path -Force -ErrorAction SilentlyContinue
        return
    }
    $entries | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $path -Encoding utf8
}

function Stop-ContractMindProcessTree {
    param([Parameter(Mandatory)][System.Diagnostics.Process]$Process)
    $queue = [System.Collections.Generic.Queue[int]]::new()
    $descendants = [System.Collections.Generic.List[int]]::new()
    $queue.Enqueue($Process.Id)
    while ($queue.Count -gt 0) {
        $current = $queue.Dequeue()
        foreach ($child in Get-CimInstance Win32_Process -Filter "ParentProcessId=$current" -ErrorAction SilentlyContinue) {
            $descendants.Add([int]$child.ProcessId)
            $queue.Enqueue([int]$child.ProcessId)
        }
    }
    for ($index = $descendants.Count - 1; $index -ge 0; $index--) {
        Stop-Process -Id $descendants[$index] -ErrorAction SilentlyContinue
    }
    Stop-Process -Id $Process.Id -ErrorAction SilentlyContinue
}

function Wait-ContractMindStartup {
    param(
        [Parameter(Mandatory)][string]$Component,
        [Parameter(Mandatory)][System.Diagnostics.Process]$Process,
        [Parameter(Mandatory)][string]$Uri,
        [int]$TimeoutSeconds = 45
    )
    try {
        Wait-ContractMindHttp -Uri $Uri -TimeoutSeconds $TimeoutSeconds | Out-Null
    } catch {
        Stop-ContractMindProcessTree -Process $Process
        Remove-ProjectPid -Component $Component
        throw
    }
}

function Start-ContractMindProcess {
    param(
        [Parameter(Mandatory)][string]$Component,
        [Parameter(Mandatory)][string]$FilePath,
        [Parameter(Mandatory)][string[]]$ArgumentList,
        [Parameter(Mandatory)][string]$WorkingDirectory
    )
    $paths = Set-ContractMindProcessPaths
    $stdout = Join-Path $paths.Logs "$Component.out.log"
    $stderr = Join-Path $paths.Logs "$Component.err.log"
    # Some launchers expose both `Path` and `PATH` in the same process
    # environment. Windows treats them as the same variable, but
    # Start-Process builds a case-insensitive dictionary and throws before the
    # child starts. Keep the canonical value only in this script process. This
    # does not modify the user or machine environment.
    $processEnvironment = [Environment]::GetEnvironmentVariables('Process')
    $pathKeys = @($processEnvironment.Keys | Where-Object { [string]$_ -ieq 'PATH' })
    if ($pathKeys.Count -gt 1) {
        $pathValue = [string]$env:Path
        foreach ($pathKey in $pathKeys) {
            [Environment]::SetEnvironmentVariable([string]$pathKey, $null, 'Process')
        }
        [Environment]::SetEnvironmentVariable('Path', $pathValue, 'Process')
    }
    $process = Start-Process -FilePath $FilePath -ArgumentList $ArgumentList -WorkingDirectory $WorkingDirectory `
        -WindowStyle Hidden -RedirectStandardOutput $stdout -RedirectStandardError $stderr -PassThru
    Save-ProjectPid -Component $Component -Process $process
    return $process
}

function Wait-ContractMindHttp {
    param([Parameter(Mandatory)][string]$Uri, [int]$TimeoutSeconds = 45)
    $deadline = [DateTime]::UtcNow.AddSeconds($TimeoutSeconds)
    do {
        try {
            $response = Invoke-WebRequest -Uri $Uri -UseBasicParsing -TimeoutSec 5
            if ($response.StatusCode -ge 200 -and $response.StatusCode -lt 400) { return $response.StatusCode }
        } catch { Start-Sleep -Milliseconds 700 }
    } while ([DateTime]::UtcNow -lt $deadline)
    throw "Timed out waiting for $Uri. Check .runtime\logs without sharing secrets."
}

function Get-EnvInt {
    param([string]$Name, [int]$Default)
    $raw = [Environment]::GetEnvironmentVariable($Name, 'Process')
    $parsed = 0
    if ($raw -and [int]::TryParse($raw, [ref]$parsed)) { return $parsed }
    return $Default
}
