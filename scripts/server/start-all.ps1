$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'common.ps1')
Initialize-ServerEnvironment
if (-not (Test-TcpEndpoint '127.0.0.1' 3306)) {
    throw 'MySQL is not reachable at 127.0.0.1:3306. No ContractMind service was started.'
}

$logDirectory = Join-Path $ServerProjectRoot 'logs'
$stateDirectory = Split-Path -Parent $ServerStateFile
New-Item -ItemType Directory -Force -Path $logDirectory, $stateDirectory | Out-Null
$records = @()
$startedThisRun = @()
if (Test-Path -LiteralPath $ServerStateFile) {
    $saved = Get-Content -LiteralPath $ServerStateFile -Raw | ConvertFrom-Json
    if ($saved) { $records = @($saved) }
}
$shellExecutable = (Get-Process -Id $PID).Path

function Start-ContractMindService(
    [string]$Name,
    [string]$ScriptName,
    [int]$Port,
    [string]$ReadyUrl,
    [string]$Identity
) {
    $listener = Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue
    if ($listener) {
        $owner = Get-Process -Id $listener[0].OwningProcess -ErrorAction SilentlyContinue
        $ownerName = if ($owner) { $owner.ProcessName } else { 'unknown' }
        throw "Port $Port is already occupied by $ownerName (PID $($listener[0].OwningProcess)). No process was stopped."
    }

    $scriptPath = Join-Path $PSScriptRoot $ScriptName
    $arguments = '-NoProfile -ExecutionPolicy Bypass -File "{0}"' -f $scriptPath
    $stdout = Join-Path $logDirectory "server-$Name.stdout.log"
    $stderr = Join-Path $logDirectory "server-$Name.stderr.log"
    $process = Start-Process -FilePath $shellExecutable -ArgumentList $arguments -WorkingDirectory $ServerProjectRoot `
        -WindowStyle Hidden -PassThru -RedirectStandardOutput $stdout -RedirectStandardError $stderr
    $record = [pscustomobject]@{
        name = $Name
        pid = $process.Id
        script = $scriptPath
        started = $process.StartTime.ToUniversalTime().ToString('o')
    }
    $script:records += $record
    $script:startedThisRun += $record
    ConvertTo-Json -InputObject @($script:records) | Set-Content -LiteralPath $ServerStateFile -Encoding UTF8

    for ($attempt = 0; $attempt -lt 60; $attempt++) {
        if ($process.HasExited) { throw "$Name exited. Inspect $stderr." }
        try {
            $response = Invoke-WebRequest -Uri $ReadyUrl -UseBasicParsing -TimeoutSec 2
            if ($response.Content -match $Identity) {
                Write-Host "$Name ready: $ReadyUrl"
                return
            }
        }
        catch { }
        Start-Sleep -Milliseconds 500
    }
    throw "$Name did not become ready. Inspect $stderr."
}

try {
    Start-ContractMindService 'backend' 'start-backend.ps1' ([int]$env:APP_PORT) `
        "http://127.0.0.1:$($env:APP_PORT)/openapi.json" 'SmartContractReview'
    Start-ContractMindService 'frontend' 'start-frontend.ps1' ([int]$env:FRONTEND_PORT) `
        "http://127.0.0.1:$($env:FRONTEND_PORT)" 'SmartContractReview'
}
catch {
    foreach ($record in @($script:startedThisRun)) {
        if (Get-Process -Id ([int]$record.pid) -ErrorAction SilentlyContinue) {
            & taskkill.exe /PID ([int]$record.pid) /T /F | Out-Null
        }
    }
    $startedPids = @($script:startedThisRun | ForEach-Object { [int]$_.pid })
    $script:records = @($script:records | Where-Object { [int]$_.pid -notin $startedPids })
    ConvertTo-Json -InputObject @($script:records) | Set-Content -LiteralPath $ServerStateFile -Encoding UTF8
    throw
}

Write-Host "ContractMind server is running: http://$($env:PUBLIC_SERVER_IP):$($env:FRONTEND_PORT)"
Write-Host 'The existing services on ports 5173, 8000, and 7687 were not inspected or modified.'
