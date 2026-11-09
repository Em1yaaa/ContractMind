param([int]$Port = 0)
. (Join-Path $PSScriptRoot 'common.ps1')
Push-Location $ProjectRoot
try {
    $appConfig = Get-AppConfig
    if ($Port -eq 0) { $Port = $appConfig.port }
    & $ProjectPython -m uvicorn app.main:app --host $appConfig.host --port $Port
    Assert-ExitCode 'Backend'
} finally { Pop-Location }
