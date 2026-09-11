$ErrorActionPreference = 'Stop'
$env:PYTHONUTF8 = '1'
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$ProjectPython = Join-Path $ProjectRoot '.venv/Scripts/python.exe'

function Assert-ExitCode([string]$Step) {
    if ($LASTEXITCODE -ne 0) { throw "$Step failed (exit $LASTEXITCODE)." }
}

function Get-AppConfig {
    if (-not (Test-Path -LiteralPath $ProjectPython)) { throw 'Run scripts/setup_windows.ps1 first.' }
    $configJson = & $ProjectPython -c 'import json; from app.core.config import get_settings; c=get_settings(); print(json.dumps(dict(host=c.app_host,port=c.app_port,frontend_port=c.frontend_port)))'
    Assert-ExitCode 'Read app configuration'
    return $configJson | ConvertFrom-Json
}
