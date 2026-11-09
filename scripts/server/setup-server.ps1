param(
    [string]$PythonExe = '',
    [switch]$SkipDatabase,
    [switch]$ForceFrontendBuild,
    [switch]$Offline
)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'common.ps1')
. (Join-Path $ServerProjectRoot 'scripts/database/common.ps1')

if (-not (Test-Path -LiteralPath $ServerEnvironmentFile)) {
    Copy-Item -LiteralPath (Join-Path $ServerProjectRoot '.env.server.example') -Destination $ServerEnvironmentFile
    throw '.env.server was created from the example. Fill every CHANGE_ME value, then run setup-server.ps1 again.'
}
Initialize-ServerEnvironment

$null = Resolve-MySqlTool 'mysql'
$frontendBuild = Join-Path $ServerProjectRoot 'frontend/dist/index.html'
$needsFrontendBuild = $ForceFrontendBuild -or -not (Test-Path -LiteralPath $frontendBuild -PathType Leaf)
$node = $null
$npm = $null
if ($needsFrontendBuild) {
    $node = Get-Command node.exe -ErrorAction SilentlyContinue
    $npm = Get-Command npm.cmd -ErrorAction SilentlyContinue
    if (-not $node -or -not $npm) {
        throw 'The prebuilt frontend is missing and Node.js/npm were not found. Install Node.js 22.12+ or rebuild the deployment package.'
    }
    & $node.Source -e "const [major,minor]=process.versions.node.split('.').map(Number); if (!(major > 22 || (major === 22 && minor >= 12))) process.exit(1)"
    Assert-LastExitCode 'Node.js version check (22.12+ required)'
}

Push-Location $ServerProjectRoot
try {
    if (-not (Test-Path -LiteralPath $ServerPython)) {
        if ($PythonExe) { & $PythonExe -m venv .venv-server }
        elseif (Get-Command py.exe -ErrorAction SilentlyContinue) { & py.exe -3.11 -m venv .venv-server }
        elseif (Get-Command python.exe -ErrorAction SilentlyContinue) { & python.exe -m venv .venv-server }
        else { throw 'Python 3.11 x64 was not found.' }
        Assert-LastExitCode 'Create isolated server Python environment'
    }
    & $ServerPython -c "import sys; assert sys.version_info[:2] == (3, 11), 'Python 3.11 x64 is required'"
    Assert-LastExitCode 'Python version check'
    $wheelhouse = Join-Path $ServerProjectRoot 'installers/wheels'
    if ($Offline -and -not (Test-Path -LiteralPath $wheelhouse -PathType Container)) {
        throw 'Offline deployment requires installers/wheels. Rebuild the package with -BundleOfflineRuntime.'
    }
    if (-not $Offline) {
        & $ServerPython -m pip install --upgrade pip
        Assert-LastExitCode 'Upgrade pip'
    }
    $pipSource = @()
    if (Test-Path -LiteralPath $wheelhouse -PathType Container) {
        $pipSource = @('--no-index', '--find-links', $wheelhouse)
        Write-Host "Installing Python dependencies from bundled wheels: $wheelhouse"
        & $ServerPython -m pip install @pipSource 'setuptools>=69' wheel
        Assert-LastExitCode 'Install bundled Python build tools'
    }
    & $ServerPython -m pip install @pipSource -r backend/requirements-lock.txt
    Assert-LastExitCode 'Install locked backend dependencies'
    & $ServerPython -m pip install @pipSource --no-build-isolation --no-deps -e ./backend
    Assert-LastExitCode 'Install ContractMind backend'

    if ($needsFrontendBuild) {
        Push-Location (Join-Path $ServerProjectRoot 'frontend')
        try {
            if ($Offline) {
                throw 'Offline deployment cannot rebuild the frontend. Include frontend/dist in the deployment package.'
            }
            if (Test-Path -LiteralPath (Join-Path $ServerProjectRoot 'frontend/package-lock.json') -PathType Leaf) {
                & $npm.Source ci
                Assert-LastExitCode 'Install locked frontend dependencies'
            }
            else {
                & $npm.Source install
                Assert-LastExitCode 'Install frontend dependencies'
            }
            & $npm.Source run build
            Assert-LastExitCode 'Build frontend'
        }
        finally { Pop-Location }
    }
    else {
        Write-Host 'Using the prebuilt frontend; Node.js is not required on this server.'
    }

    foreach ($directory in @(
        'storage/contracts', 'storage/pages', 'storage/crops', 'storage/reports', 'storage/temp', 'logs'
    )) {
        New-Item -ItemType Directory -Force -Path (Join-Path $ServerProjectRoot $directory) | Out-Null
    }

    if (-not $SkipDatabase) {
        & $ServerPython -m alembic -c backend/alembic.ini upgrade head
        Assert-LastExitCode 'Apply database migrations'
        & $ServerPython -m app.scripts.seed
        Assert-LastExitCode 'Run idempotent seed'
    }
    else {
        Write-Host 'Database migration skipped. Run setup-server.ps1 without -SkipDatabase after MySQL is ready.'
    }
}
finally { Pop-Location }

Write-Host 'Server setup completed.'
Write-Host 'Next: run scripts/server/setup-firewall.ps1 as Administrator, then scripts/server/start-all.ps1.'
