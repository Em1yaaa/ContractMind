. (Join-Path $PSScriptRoot 'common.ps1')
Push-Location $ProjectRoot
try {
    $appConfig = Get-AppConfig
    & $ProjectPython -m uvicorn app.main:app --host $appConfig.host --port $appConfig.port
    Assert-ExitCode 'Backend'
} finally { Pop-Location }
