$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'common.ps1')
Initialize-ServerEnvironment
if (-not (Test-Path -LiteralPath $ServerPython -PathType Leaf)) {
    throw 'Server virtual environment is missing. Run scripts/server/setup-server.ps1 first.'
}

Push-Location $ServerProjectRoot
try {
    Write-Host "ContractMind backend: http://$($env:PUBLIC_SERVER_IP):$($env:APP_PORT)"
    & $ServerPython -m uvicorn app.main:app --host $env:APP_HOST --port ([int]$env:APP_PORT) --workers 1
    Assert-LastExitCode 'Server backend'
}
finally { Pop-Location }
