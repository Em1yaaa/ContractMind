param([int]$Port = 0)
. (Join-Path $PSScriptRoot 'common.ps1')
Push-Location (Join-Path $ProjectRoot 'frontend')
try {
    $appConfig = Get-AppConfig
    if ($Port -eq 0) { $Port = $appConfig.frontend_port }
    if (-not $env:BACKEND_URL) { $env:BACKEND_URL = "http://127.0.0.1:$($appConfig.port)" }
    & npm.cmd run dev -- --host 127.0.0.1 --port $Port
    Assert-ExitCode 'Frontend'
} finally { Pop-Location }
