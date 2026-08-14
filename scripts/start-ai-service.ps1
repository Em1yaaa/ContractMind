param([int]$QwenTimeoutSeconds = 120)
. (Join-Path $PSScriptRoot 'contractmind-common.ps1')
$root = Get-ContractMindRoot
Import-ContractMindEnv -Root $root
Set-ContractMindProcessPaths -Root $root | Out-Null
$port = Get-EnvInt 'AI_SERVICE_PORT' 8000
try {
    $status = (Invoke-WebRequest -Uri "http://127.0.0.1:$port/health" -UseBasicParsing -TimeoutSec 3).StatusCode
    if ($status -eq 200) { Write-Host "AI Service already healthy on port $port"; exit 0 }
} catch { Assert-PortAvailable -Port $port -Purpose 'AI Service' }
$python = Join-Path $root 'ai-service\.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) { throw 'Missing ai-service\.venv. Create the project-local virtual environment first.' }
$env:QWEN_TIMEOUT_SECONDS = [string]$QwenTimeoutSeconds
Write-Host "QWEN_API_KEY loaded=$(-not [string]::IsNullOrWhiteSpace($env:QWEN_API_KEY))"
Write-Host "Using process-only Qwen timeout: $QwenTimeoutSeconds seconds"
$process = Start-ContractMindProcess -Component 'ai-service' -FilePath $python `
    -ArgumentList @('-m','uvicorn','app.main:app','--host','127.0.0.1','--port',[string]$port) `
    -WorkingDirectory (Join-Path $root 'ai-service')
Wait-ContractMindStartup -Component 'ai-service' -Process $process -Uri "http://127.0.0.1:$port/health" -TimeoutSeconds 60
Write-Host "AI Service started: PID $($process.Id), http://127.0.0.1:$port"
