param(
    [switch]$IncludeDatabaseDump,
    [switch]$BundleOfflineRuntime
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$distributionRoot = [IO.Path]::GetFullPath((Join-Path $projectRoot 'dist-deploy'))
$packageRoot = [IO.Path]::GetFullPath((Join-Path $distributionRoot 'ContractMind-Server'))
$zipPath = [IO.Path]::GetFullPath((Join-Path $distributionRoot 'ContractMind-Server.zip'))

function Assert-SafeDistributionPath([string]$Path) {
    $full = [IO.Path]::GetFullPath($Path)
    $prefix = $distributionRoot.TrimEnd('\') + '\'
    if (-not $full.StartsWith($prefix, [StringComparison]::OrdinalIgnoreCase)) {
        throw "Refusing to modify path outside dist-deploy: $full"
    }
}

function Copy-FilteredDirectory(
    [string]$SourceRelative,
    [string]$DestinationRelative,
    [string[]]$ExcludedDirectories = @(),
    [string[]]$ExcludedFiles = @()
) {
    $source = [IO.Path]::GetFullPath((Join-Path $projectRoot $SourceRelative)).TrimEnd('\')
    $destination = Join-Path $packageRoot $DestinationRelative
    if (-not (Test-Path -LiteralPath $source -PathType Container)) { throw "Missing source directory: $source" }
    foreach ($file in Get-ChildItem -LiteralPath $source -File -Recurse) {
        $relative = $file.FullName.Substring($source.Length).TrimStart('\')
        $segments = $relative.Split('\')
        if ($segments | Where-Object { $ExcludedDirectories -contains $_ }) { continue }
        if ($ExcludedFiles -contains $file.Name) { continue }
        $target = Join-Path $destination $relative
        New-Item -ItemType Directory -Force -Path (Split-Path -Parent $target) | Out-Null
        Copy-Item -LiteralPath $file.FullName -Destination $target
    }
}

function Save-OfficialDownload([string]$Url, [string]$Destination) {
    if (Test-Path -LiteralPath $Destination -PathType Leaf) {
        Write-Host "Using cached download: $Destination"
        return
    }
    Write-Host "Downloading $Url"
    Invoke-WebRequest -Uri $Url -UseBasicParsing -OutFile $Destination
    if (-not (Test-Path -LiteralPath $Destination -PathType Leaf) -or (Get-Item $Destination).Length -lt 1MB) {
        throw "Official download is incomplete: $Destination"
    }
}

$npm = Get-Command npm.cmd -ErrorAction SilentlyContinue
if (-not $npm) { throw 'npm is required on the development computer to create the prebuilt frontend.' }
Push-Location (Join-Path $projectRoot 'frontend')
try {
    if (-not (Test-Path -LiteralPath 'node_modules' -PathType Container)) {
        & $npm.Source ci
        if ($LASTEXITCODE -ne 0) { throw 'npm ci failed while preparing the deployment frontend.' }
    }
    & $npm.Source run build
    if ($LASTEXITCODE -ne 0) { throw 'Frontend production build failed.' }
}
finally { Pop-Location }

New-Item -ItemType Directory -Force -Path $distributionRoot | Out-Null
Assert-SafeDistributionPath $packageRoot
Assert-SafeDistributionPath $zipPath
if (Test-Path -LiteralPath $packageRoot) { Remove-Item -LiteralPath $packageRoot -Recurse -Force }
if (Test-Path -LiteralPath $zipPath) { Remove-Item -LiteralPath $zipPath -Force }
New-Item -ItemType Directory -Force -Path $packageRoot | Out-Null

Copy-FilteredDirectory 'backend' 'backend' @('__pycache__', '.pytest_cache', '.ruff_cache', 'tests', 'smart_contract_review.egg-info', 'build', 'dist')
Copy-FilteredDirectory 'frontend' 'frontend' @('node_modules', 'test-results', 'playwright-report', 'tests')
Copy-FilteredDirectory 'demo_data' 'demo_data' @('__pycache__')
Copy-FilteredDirectory 'evaluation' 'evaluation' @('__pycache__', '.pytest_cache', 'results')
Copy-FilteredDirectory 'docs' 'docs' @('verification')
Copy-FilteredDirectory 'scripts/server' 'scripts/server' @('__pycache__')
Copy-FilteredDirectory 'scripts/database' 'scripts/database'
Copy-Item -LiteralPath (Join-Path $projectRoot 'scripts/contractmind-control.ps1') -Destination (Join-Path $packageRoot 'scripts/contractmind-control.ps1')

foreach ($file in @(
    '.env.example', '.env.local.example', '.env.server.example',
    'README.md', 'LOCAL_DEVELOPMENT.md', 'SERVER_DEPLOYMENT.md'
)) {
    $source = Join-Path $projectRoot $file
    if (-not (Test-Path -LiteralPath $source -PathType Leaf)) { throw "Missing package file: $source" }
    Copy-Item -LiteralPath $source -Destination (Join-Path $packageRoot $file)
}
Get-ChildItem -LiteralPath $projectRoot -Filter '*.cmd' -File | ForEach-Object {
    Copy-Item -LiteralPath $_.FullName -Destination (Join-Path $packageRoot $_.Name)
}

foreach ($directory in @('storage', 'logs', 'database')) {
    New-Item -ItemType Directory -Force -Path (Join-Path $packageRoot $directory) | Out-Null
}

$installerRoot = Join-Path $packageRoot 'installers'
New-Item -ItemType Directory -Force -Path $installerRoot | Out-Null
Set-Content -LiteralPath (Join-Path $installerRoot 'README.txt') -Encoding UTF8 -Value @(
    'Place optional offline installers in this directory. The deployment script uses them before downloading.',
    'Supported: python-3.11.*-amd64.exe, node-v*-x64.msi, mysql-8.4.*-winx64.zip, VC_redist.x64.exe.',
    'Run build-server-package.ps1 -BundleOfflineRuntime to create a complete offline dependency bundle.'
)
Set-Content -LiteralPath (Join-Path $packageRoot 'storage/.gitkeep') -Value '' -Encoding ASCII
Set-Content -LiteralPath (Join-Path $packageRoot 'logs/.gitkeep') -Value '' -Encoding ASCII

$databaseIncluded = $false
if ($IncludeDatabaseDump) {
    $dump = Join-Path $projectRoot 'deploy/database/smart_contract_review.sql'
    if (-not (Test-Path -LiteralPath $dump -PathType Leaf)) {
        throw 'Database dump not found. Run scripts/database/export-local-db.ps1 first.'
    }
    Copy-Item -LiteralPath $dump -Destination (Join-Path $packageRoot 'database/smart_contract_review.sql')
    $databaseIncluded = $true
}

if ($BundleOfflineRuntime) {
    Save-OfficialDownload 'https://www.python.org/ftp/python/3.11.9/python-3.11.9-amd64.exe' `
        (Join-Path $installerRoot 'python-3.11.9-amd64.exe')
    Save-OfficialDownload 'https://nodejs.org/dist/v24.21.0/node-v24.21.0-x64.msi' `
        (Join-Path $installerRoot 'node-v24.21.0-x64.msi')
    Save-OfficialDownload 'https://cdn.mysql.com/Downloads/MySQL-8.4/mysql-8.4.11-winx64.zip' `
        (Join-Path $installerRoot 'mysql-8.4.11-winx64.zip')
    Save-OfficialDownload 'https://aka.ms/vs/17/release/vc_redist.x64.exe' `
        (Join-Path $installerRoot 'VC_redist.x64.exe')

    $wheelhouse = Join-Path $installerRoot 'wheels'
    New-Item -ItemType Directory -Force -Path $wheelhouse | Out-Null
    $downloadPython = Join-Path $projectRoot '.venv/Scripts/python.exe'
    if (-not (Test-Path -LiteralPath $downloadPython -PathType Leaf)) {
        $downloadPython = (Get-Command python.exe -ErrorAction Stop).Source
    }
    & $downloadPython -m pip download --dest $wheelhouse --only-binary=:all: `
        --platform win_amd64 --python-version 311 --implementation cp --abi cp311 `
        -r (Join-Path $projectRoot 'backend/requirements-lock.txt') 'setuptools>=69' wheel
    if ($LASTEXITCODE -ne 0) { throw 'Failed to build the Windows Python 3.11 offline wheelhouse.' }
}

$forbidden = Get-ChildItem -LiteralPath $packageRoot -Recurse -Force | Where-Object {
    $_.Name -in @('node_modules', '.venv', '.venv-server', '__pycache__', '.git', '.env', '.env.local', '.env.server')
}
if ($forbidden) { throw "Forbidden deployment content found: $($forbidden.FullName -join ', ')" }
$possibleSecrets = Get-ChildItem -LiteralPath $packageRoot -File -Recurse |
    Where-Object { $_.Extension -in @('.env', '.example', '.md', '.py', '.ts', '.vue', '.ps1') } |
    Select-String -Pattern '(?i)[=:]\s*sk-[A-Za-z0-9_-]{16,}' -ErrorAction SilentlyContinue
if ($possibleSecrets) { throw 'Possible API key material was found in the deployment package.' }

$manifest = @(
    'ContractMind Windows Server deployment package',
    "Created: $([DateTime]::UtcNow.ToString('u')) UTC",
    'Frontend: 5174',
    'Backend: 8001',
    'MySQL: 127.0.0.1:3306',
    'Frontend runtime: prebuilt assets served by Python; Node.js is not required on the server',
    "Offline runtime bundled: $BundleOfflineRuntime",
    "Database snapshot included: $databaseIncluded",
    'Environment/API/database connection secrets included: false',
    'A database snapshot, when included, can contain business records and password hashes; protect the ZIP.'
)
Set-Content -LiteralPath (Join-Path $packageRoot 'DEPLOYMENT_MANIFEST.txt') -Value $manifest -Encoding UTF8
Compress-Archive -LiteralPath $packageRoot -DestinationPath $zipPath -CompressionLevel Optimal

Write-Host "Server package directory: $packageRoot"
Write-Host "Server ZIP: $zipPath"
Write-Host "Database snapshot included: $databaseIncluded"
