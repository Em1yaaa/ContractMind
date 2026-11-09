$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'common.ps1')
Initialize-ServerEnvironment
$frontendRoot = Join-Path $ServerProjectRoot 'frontend'
if (-not (Test-Path -LiteralPath (Join-Path $frontendRoot 'dist/index.html'))) {
    throw 'Server frontend build is missing. Run scripts/server/setup-server.ps1 first.'
}

Push-Location $frontendRoot
try {
    Write-Host "ContractMind frontend: http://$($env:PUBLIC_SERVER_IP):$($env:FRONTEND_PORT)"
    & $ServerPython (Join-Path $PSScriptRoot 'static_frontend.py') `
        --root (Join-Path $frontendRoot 'dist') --host 0.0.0.0 --port ([int]$env:FRONTEND_PORT)
    Assert-LastExitCode 'Server frontend'
}
finally { Pop-Location }
