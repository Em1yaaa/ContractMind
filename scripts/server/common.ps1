Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$script:ServerProjectRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$script:ServerEnvironmentFile = Join-Path $script:ServerProjectRoot '.env.server'
$script:ServerPython = Join-Path $script:ServerProjectRoot '.venv-server/Scripts/python.exe'
$script:ServerStateFile = Join-Path $script:ServerProjectRoot 'storage/temp/server-services.json'

function Import-EnvironmentFile([Parameter(Mandatory = $true)][string]$Path) {
    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) {
        throw "Server environment file not found: $Path. Copy .env.server.example to .env.server and fill it first."
    }
    foreach ($rawLine in Get-Content -LiteralPath $Path -Encoding UTF8) {
        $line = $rawLine.Trim()
        if (-not $line -or $line.StartsWith('#')) { continue }
        $separator = $line.IndexOf('=')
        if ($separator -lt 1) { throw "Invalid environment line in ${Path}: $rawLine" }
        $name = $line.Substring(0, $separator).Trim()
        $value = $line.Substring($separator + 1).Trim()
        if ($value.Length -ge 2 -and (($value[0] -eq '"' -and $value[-1] -eq '"') -or ($value[0] -eq "'" -and $value[-1] -eq "'"))) {
            $value = $value.Substring(1, $value.Length - 2)
        }
        if ($name -notmatch '^[A-Za-z_][A-Za-z0-9_]*$') { throw "Invalid environment name: $name" }
        [Environment]::SetEnvironmentVariable($name, $value, 'Process')
    }
    $env:CONTRACTMIND_ENV_FILE = [IO.Path]::GetFullPath($Path)
}

function Assert-ServerEnvironment {
    $required = @(
        'APP_ENV', 'APP_HOST', 'APP_PORT', 'FRONTEND_PORT', 'PUBLIC_SERVER_IP',
        'DB_HOST', 'DB_PORT', 'DB_NAME', 'DB_USER', 'DB_PASSWORD',
        'JWT_SECRET_KEY', 'DEMO_ADMIN_PASSWORD', 'CORS_ORIGINS', 'VITE_API_BASE_URL'
    )
    foreach ($name in $required) {
        $value = [Environment]::GetEnvironmentVariable($name, 'Process')
        if (-not $value -or $value -like 'CHANGE_ME*') { throw "Set a real value for $name in .env.server." }
    }
    if ($env:APP_ENV -ne 'server') { throw 'APP_ENV must be server in .env.server.' }
    if ($env:APP_HOST -ne '0.0.0.0' -or $env:APP_PORT -ne '8001') {
        throw 'Server backend must use APP_HOST=0.0.0.0 and APP_PORT=8001.'
    }
    if ($env:FRONTEND_PORT -ne '5174') { throw 'Server frontend must use FRONTEND_PORT=5174.' }
    if ($env:DB_HOST -ne '127.0.0.1' -or $env:DB_PORT -ne '3306') {
        throw 'Server MySQL must use DB_HOST=127.0.0.1 and DB_PORT=3306.'
    }
    if ($env:JWT_SECRET_KEY.Length -lt 32) { throw 'JWT_SECRET_KEY must contain at least 32 characters.' }
    $frontendOrigin = "http://$($env:PUBLIC_SERVER_IP):5174"
    $apiBase = "http://$($env:PUBLIC_SERVER_IP):8001/api/v1"
    if ($env:CORS_ORIGINS.Split(',').Trim() -notcontains $frontendOrigin) {
        throw "CORS_ORIGINS must include $frontendOrigin."
    }
    if ($env:VITE_API_BASE_URL.TrimEnd('/') -ne $apiBase) {
        throw "VITE_API_BASE_URL must be $apiBase."
    }
    if ($env:LLM_PROVIDER -eq 'qwen') {
        foreach ($name in @('QWEN_API_KEY', 'QWEN_MODEL')) {
            $value = [Environment]::GetEnvironmentVariable($name, 'Process')
            if (-not $value -or $value -like 'CHANGE_ME*') { throw "Set $name for the Qwen server environment." }
        }
    }
}

function Initialize-ServerEnvironment {
    Import-EnvironmentFile $script:ServerEnvironmentFile
    Assert-ServerEnvironment
}

function Assert-LastExitCode([Parameter(Mandatory = $true)][string]$Step) {
    if ($LASTEXITCODE -ne 0) { throw "$Step failed with exit code $LASTEXITCODE." }
}

function Test-TcpEndpoint([Parameter(Mandatory = $true)][string]$HostName, [Parameter(Mandatory = $true)][int]$Port, [int]$TimeoutMilliseconds = 2500) {
    $client = New-Object System.Net.Sockets.TcpClient
    try {
        $result = $client.BeginConnect($HostName, $Port, $null, $null)
        if (-not $result.AsyncWaitHandle.WaitOne($TimeoutMilliseconds, $false)) { return $false }
        $client.EndConnect($result)
        return $true
    }
    catch { return $false }
    finally { $client.Close() }
}
