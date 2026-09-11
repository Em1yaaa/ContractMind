param([string]$PythonExe = '', [switch]$SkipFrontend, [switch]$InstallPaddle)
. (Join-Path $PSScriptRoot 'common.ps1')
Push-Location $ProjectRoot
try {
    if (-not (Test-Path -LiteralPath '.env')) { Copy-Item -LiteralPath '.env.example' -Destination '.env' }
    if (-not (Test-Path -LiteralPath $ProjectPython)) {
        if ($PythonExe) { & $PythonExe -m venv .venv }
        elseif (Get-Command py -ErrorAction SilentlyContinue) { & py -3.11 -m venv .venv }
        else { & python -m venv .venv }
        Assert-ExitCode 'Create Python environment (Python 3.11 recommended)'
    }
    & $ProjectPython -c 'import sys; assert sys.version_info >= (3,11), "Python 3.11+ required"'
    Assert-ExitCode 'Python version'
    & $ProjectPython -m pip install --upgrade pip
    Assert-ExitCode 'Upgrade pip'
    & $ProjectPython -m pip install -r backend/requirements-lock.txt
    Assert-ExitCode 'Install Python dependencies'
    & $ProjectPython -m pip install -e './backend[dev]'
    Assert-ExitCode 'Install application'
    if ($InstallPaddle) {
        & $ProjectPython -m pip install -r backend/requirements-ocr.txt
        Assert-ExitCode 'Install optional PaddleOCR'
    }
    if (-not $SkipFrontend) {
        Push-Location frontend
        try { & npm.cmd ci; Assert-ExitCode 'Install frontend dependencies' }
        finally { Pop-Location }
    }
    & (Join-Path $PSScriptRoot 'init_db.ps1')
    & $ProjectPython -m app.scripts.generate_demo
    Assert-ExitCode 'Generate synthetic demo contracts'
    Write-Host 'Setup complete. Start: powershell -ExecutionPolicy Bypass -File scripts/start_all.ps1'
} finally { Pop-Location }
