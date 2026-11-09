param(
    [int]$FrontendPort = 0,
    [int]$BackendPort = 0
)
. (Join-Path $PSScriptRoot 'common.ps1')
$appConfig = Get-AppConfig
if ($FrontendPort -eq 0) { $FrontendPort = $appConfig.frontend_port }
if ($BackendPort -eq 0) { $BackendPort = $appConfig.port }
$logDir = Join-Path $ProjectRoot 'logs'
$stateDir = Join-Path $ProjectRoot 'storage/temp'
New-Item -ItemType Directory -Force -Path $logDir, $stateDir | Out-Null
$statePath = Join-Path $stateDir 'services.json'
$processRecords = @()
if (Test-Path -LiteralPath $statePath) { $processRecords = Get-Content -LiteralPath $statePath -Raw | ConvertFrom-Json }
$shellExe = (Get-Process -Id $PID).Path

function Start-AppService([string]$Name, [string]$Script, [int]$Port, [string]$Url, [string]$Extra = '') {
    $listener = Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue
    if ($listener) {
        try {
            $response = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 5
            if ($Name -eq 'backend') {
                $apiSchema = Invoke-RestMethod -Uri "http://127.0.0.1:$Port/openapi.json" -TimeoutSec 5
                if ($apiSchema.info.title -ne 'SmartContractReview') { throw 'Port belongs to another application.' }
            } elseif ($response.Content -notmatch 'SmartContractReview') { throw 'Port belongs to another application.' }
        }
        catch { throw "Port $Port is occupied and $Url is not ready. Existing processes were left running." }
        Write-Host "$Name is already serving $Url"
        return
    }
    $scriptPath = Join-Path $PSScriptRoot $Script
    $argsLine = '-NoProfile -ExecutionPolicy Bypass -File "{0}" {1}' -f $scriptPath, $Extra
    $process = Start-Process -FilePath $shellExe -ArgumentList $argsLine -WorkingDirectory $ProjectRoot -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $logDir "$Name.stdout.log") -RedirectStandardError (Join-Path $logDir "$Name.stderr.log")
    $script:processRecords += [pscustomobject]@{ name=$Name; pid=$process.Id; script=$scriptPath; started=$process.StartTime.ToUniversalTime().ToString('o') }
    ConvertTo-Json -InputObject @($script:processRecords) | Set-Content -LiteralPath $statePath -Encoding UTF8
    $ready = $false
    for ($attempt = 0; $attempt -lt 40; $attempt++) {
        if ($process.HasExited) { throw "$Name exited. Inspect logs/$Name.stderr.log." }
        try { $null = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 2; $ready=$true; break }
        catch { Start-Sleep -Milliseconds 500 }
    }
    if (-not $ready) { throw "$Name did not become ready. Inspect logs/$Name.stderr.log." }
    Write-Host "$Name ready: $Url"
}

Start-AppService 'backend' 'start_backend.ps1' $BackendPort "http://127.0.0.1:$BackendPort/api/v1/health" "-Port $BackendPort"
Start-AppService 'frontend' 'start_frontend.ps1' $FrontendPort "http://127.0.0.1:$FrontendPort" "-Port $FrontendPort -BackendPort $BackendPort"
Write-Host "Frontend: http://127.0.0.1:$FrontendPort  Swagger: http://127.0.0.1:$BackendPort/docs"
