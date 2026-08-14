. (Join-Path $PSScriptRoot 'contractmind-common.ps1')
$root = Get-ContractMindRoot
Import-ContractMindEnv -Root $root
Set-ContractMindProcessPaths -Root $root | Out-Null
$port = Get-EnvInt 'FRONTEND_PORT' 5173
try {
    $status = (Invoke-WebRequest -Uri "http://127.0.0.1:$port/" -UseBasicParsing -TimeoutSec 3).StatusCode
    if ($status -eq 200) { Write-Host "Frontend already healthy on port $port"; exit 0 }
} catch { Assert-PortAvailable -Port $port -Purpose 'Vite frontend' }
if (-not (Get-Command npm.cmd -ErrorAction SilentlyContinue)) { throw 'npm.cmd was not found. Global Node/npm configuration was not changed.' }
$process = Start-ContractMindProcess -Component 'frontend' -FilePath 'npm.cmd' `
    -ArgumentList @('run','dev','--','--host','127.0.0.1','--port',[string]$port) `
    -WorkingDirectory (Join-Path $root 'frontend')
Wait-ContractMindStartup -Component 'frontend' -Process $process -Uri "http://127.0.0.1:$port/" -TimeoutSeconds 60
Write-Host "Frontend started: PID $($process.Id), http://127.0.0.1:$port"
