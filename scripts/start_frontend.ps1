param(
    [int]$Port = 0,
    [int]$BackendPort = 0
)
. (Join-Path $PSScriptRoot 'common.ps1')
Push-Location (Join-Path $ProjectRoot 'frontend')
try {
    $appConfig = Get-AppConfig
    if ($Port -eq 0) { $Port = $appConfig.frontend_port }
    if ($BackendPort -eq 0) { $BackendPort = $appConfig.port }
    $env:BACKEND_URL = "http://127.0.0.1:$BackendPort"
    $env:VITE_BACKEND_DOCS_URL = "http://127.0.0.1:$BackendPort/docs"
    & npm.cmd run dev -- --host 127.0.0.1 --port $Port
    Assert-ExitCode 'Frontend'
} finally { Pop-Location }
