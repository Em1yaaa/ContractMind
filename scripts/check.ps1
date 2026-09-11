param([switch]$Browser)
. (Join-Path $PSScriptRoot 'common.ps1')
Push-Location $ProjectRoot
try {
    & $ProjectPython -m ruff check backend evaluation
    Assert-ExitCode 'Ruff'
    & $ProjectPython -m pytest backend/tests --junitxml=docs/verification/pytest.xml
    Assert-ExitCode 'Pytest'
    Push-Location frontend
    try {
        & npm.cmd run type-check
        Assert-ExitCode 'TypeScript'
        & npm.cmd run build
        Assert-ExitCode 'Vite build'
        if ($Browser) {
            $appConfig = Get-AppConfig
            $env:FRONTEND_URL = "http://127.0.0.1:$($appConfig.frontend_port)"
            & npm.cmd run test:e2e
            Assert-ExitCode 'Playwright (start both services first)'
        }
    } finally { Pop-Location }
} finally { Pop-Location }
