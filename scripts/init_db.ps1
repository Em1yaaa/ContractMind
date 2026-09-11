. (Join-Path $PSScriptRoot 'common.ps1')
Push-Location $ProjectRoot
try {
    if (-not (Test-Path -LiteralPath $ProjectPython)) { throw 'Run setup_windows.ps1 first.' }
    & $ProjectPython -m alembic -c backend/alembic.ini upgrade head
    Assert-ExitCode 'Database migration'
    & $ProjectPython -m app.scripts.seed
    Assert-ExitCode 'Idempotent seed'
} finally { Pop-Location }
