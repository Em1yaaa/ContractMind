[CmdletBinding()]
param(
    [ValidateSet('Start', 'Stop', 'Restart', 'Status')]
    [string]$Action = 'Status',

    [ValidateSet('Auto', 'Local', 'Server')]
    [string]$Mode = 'Auto',

    [ValidateRange(1, 65535)]
    [int]$LocalFrontendPort = 5174,

    [ValidateRange(1, 65535)]
    [int]$LocalBackendPort = 8001,

    [switch]$OpenBrowser
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$controlProjectRoot = Split-Path -Parent $PSScriptRoot
$controlShell = (Get-Process -Id $PID).Path

function Resolve-ControlMode {
    if ($Mode -ne 'Auto') { return $Mode }

    $serverEnvironment = Join-Path $controlProjectRoot '.env.server'
    if (Test-Path -LiteralPath $serverEnvironment -PathType Leaf) {
        $isServer = Get-Content -LiteralPath $serverEnvironment -Encoding UTF8 |
            Where-Object { $_ -match '^\s*APP_ENV\s*=\s*["'']?server["'']?\s*$' } |
            Select-Object -First 1
        if ($isServer) { return 'Server' }
    }
    return 'Local'
}

function Get-EnvironmentValue([string]$Path, [string]$Name, [string]$DefaultValue) {
    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) { return $DefaultValue }
    foreach ($rawLine in Get-Content -LiteralPath $Path -Encoding UTF8) {
        $line = $rawLine.Trim()
        if (-not $line -or $line.StartsWith('#')) { continue }
        $separator = $line.IndexOf('=')
        if ($separator -lt 1) { continue }
        if ($line.Substring(0, $separator).Trim() -ne $Name) { continue }
        $value = $line.Substring($separator + 1).Trim().Trim('"').Trim("'")
        if ($value) { return $value }
    }
    return $DefaultValue
}

function Invoke-ProjectScript([string]$Path, [string[]]$Arguments = @()) {
    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) {
        throw "Required script not found: $Path"
    }
    & $controlShell -NoProfile -ExecutionPolicy Bypass -File $Path @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "Script failed with exit code $LASTEXITCODE`: $Path"
    }
}

function Test-HttpEndpoint([string]$Url, [string]$Identity = '') {
    try {
        $response = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 4
        if ($response.StatusCode -lt 200 -or $response.StatusCode -ge 400) { return $false }
        if ($Identity -and $response.Content -notmatch [regex]::Escape($Identity)) { return $false }
        return $true
    }
    catch { return $false }
}

function Get-ControlTarget([string]$ResolvedMode) {
    if ($ResolvedMode -eq 'Server') {
        $serverEnvironment = Join-Path $controlProjectRoot '.env.server'
        $frontendPort = [int](Get-EnvironmentValue $serverEnvironment 'FRONTEND_PORT' '5174')
        $backendPort = [int](Get-EnvironmentValue $serverEnvironment 'APP_PORT' '8001')
        $publicHost = Get-EnvironmentValue $serverEnvironment 'PUBLIC_SERVER_IP' '127.0.0.1'
        return [pscustomobject]@{
            Mode = 'Server'
            FrontendPort = $frontendPort
            BackendPort = $backendPort
            FrontendUrl = "http://${publicHost}:$frontendPort"
            LocalFrontendUrl = "http://127.0.0.1:$frontendPort"
            BackendHealthUrl = "http://127.0.0.1:$backendPort/openapi.json"
            BackendIdentity = 'SmartContractReview'
            StartScript = Join-Path $controlProjectRoot 'scripts/server/start-all.ps1'
            StopScript = Join-Path $controlProjectRoot 'scripts/server/stop-all.ps1'
        }
    }

    return [pscustomobject]@{
        Mode = 'Local'
        FrontendPort = $LocalFrontendPort
        BackendPort = $LocalBackendPort
        FrontendUrl = "http://127.0.0.1:$LocalFrontendPort"
        LocalFrontendUrl = "http://127.0.0.1:$LocalFrontendPort"
        BackendHealthUrl = "http://127.0.0.1:$LocalBackendPort/api/v1/health"
        BackendIdentity = ''
        StartScript = Join-Path $controlProjectRoot 'scripts/start_all.ps1'
        StopScript = Join-Path $controlProjectRoot 'scripts/stop_all.ps1'
    }
}

function Show-ControlStatus($Target) {
    $backendReady = Test-HttpEndpoint $Target.BackendHealthUrl $Target.BackendIdentity
    $frontendReady = Test-HttpEndpoint $Target.LocalFrontendUrl 'SmartContractReview'
    $backendText = if ($backendReady) { 'ready' } else { 'stopped/unavailable' }
    $frontendText = if ($frontendReady) { 'ready' } else { 'stopped/unavailable' }
    Write-Host "Mode: $($Target.Mode)"
    Write-Host "Backend [$($Target.BackendPort)]: $backendText"
    Write-Host "Frontend [$($Target.FrontendPort)]: $frontendText"
    return [pscustomobject]@{ BackendReady = $backendReady; FrontendReady = $frontendReady }
}

function Start-ControlTarget($Target) {
    Write-Host "Starting ContractMind ($($Target.Mode))..."
    if ($Target.Mode -eq 'Server') {
        Invoke-ProjectScript $Target.StartScript
    }
    else {
        Invoke-ProjectScript $Target.StartScript @(
            '-FrontendPort', [string]$Target.FrontendPort,
            '-BackendPort', [string]$Target.BackendPort
        )
    }
    $status = Show-ControlStatus $Target
    if (-not $status.BackendReady -or -not $status.FrontendReady) {
        throw 'ContractMind did not pass the final readiness check. Inspect the logs directory.'
    }
    Write-Host "ContractMind is ready: $($Target.FrontendUrl)"
    Write-Host "Swagger: http://127.0.0.1:$($Target.BackendPort)/docs"
    if ($OpenBrowser) {
        try { Start-Process $Target.FrontendUrl }
        catch { Write-Warning "Could not open the default browser: $($_.Exception.Message)" }
    }
}

function Stop-ControlTarget($Target) {
    Write-Host "Stopping ContractMind ($($Target.Mode))..."
    Invoke-ProjectScript $Target.StopScript
    Start-Sleep -Milliseconds 400
    $null = Show-ControlStatus $Target
    Write-Host 'ContractMind managed processes have been stopped.'
}

try {
    $resolvedMode = Resolve-ControlMode
    $target = Get-ControlTarget $resolvedMode
    switch ($Action) {
        'Start' { Start-ControlTarget $target }
        'Stop' { Stop-ControlTarget $target }
        'Restart' {
            Stop-ControlTarget $target
            Start-ControlTarget $target
        }
        'Status' { $null = Show-ControlStatus $target }
    }
    exit 0
}
catch {
    Write-Error $_.Exception.Message
    exit 1
}
