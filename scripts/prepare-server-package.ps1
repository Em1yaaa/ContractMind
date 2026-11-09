[CmdletBinding()]
param(
    [switch]$OnlineOnly,
    [switch]$SkipDatabase
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$dumpFile = Join-Path $projectRoot 'deploy/database/smart_contract_review.sql'

function Read-DotEnv([string]$Path) {
    $values = @{}
    foreach ($rawLine in Get-Content -LiteralPath $Path -Encoding UTF8) {
        $line = $rawLine.Trim()
        if (-not $line -or $line.StartsWith('#')) { continue }
        $separator = $line.IndexOf('=')
        if ($separator -lt 1) { continue }
        $values[$line.Substring(0, $separator).Trim()] = $line.Substring($separator + 1).Trim().Trim('"').Trim("'")
    }
    return $values
}

if (-not $SkipDatabase) {
    Write-Host 'Exporting the current local MySQL database snapshot...'
    $environment = Read-DotEnv (Join-Path $projectRoot '.env')
    $databaseUrl = [string]$environment['DATABASE_URL']
    $match = [regex]::Match(
        $databaseUrl,
        '^mysql(?:\+pymysql)?://(?<user>[^:]+):(?<password>[^@]*)@(?<host>[^:/?]+)(?::(?<port>\d+))?/(?<database>[^?]+)'
    )
    if ($match.Success) {
        . (Join-Path $projectRoot 'scripts/database/common.ps1')
        $mysqldump = Resolve-MySqlTool 'mysqldump'
        $user = [Uri]::UnescapeDataString($match.Groups['user'].Value)
        $password = [Uri]::UnescapeDataString($match.Groups['password'].Value)
        $hostName = $match.Groups['host'].Value
        $port = if ($match.Groups['port'].Success) { $match.Groups['port'].Value } else { '3306' }
        $database = [Uri]::UnescapeDataString($match.Groups['database'].Value)
        if ($database -notmatch '^[A-Za-z0-9_]+$') { throw 'The local database name is invalid.' }
        New-Item -ItemType Directory -Force -Path (Split-Path -Parent $dumpFile) | Out-Null
        $previousPassword = $env:MYSQL_PWD
        try {
            $env:MYSQL_PWD = $password
            & $mysqldump "--host=$hostName" "--port=$port" "--user=$user" `
                '--default-character-set=utf8mb4' '--single-transaction' '--quick' '--routines' '--triggers' `
                '--events' '--hex-blob' '--no-tablespaces' '--set-gtid-purged=OFF' `
                "--result-file=$dumpFile" $database
            if ($LASTEXITCODE -ne 0) { throw "mysqldump failed with exit code $LASTEXITCODE." }
        }
        finally {
            if ($null -eq $previousPassword) { Remove-Item Env:MYSQL_PWD -ErrorAction SilentlyContinue }
            else { $env:MYSQL_PWD = $previousPassword }
            $password = $null
        }
    }
    else {
        Write-Host 'DATABASE_URL could not be parsed; switching to the secure interactive database exporter.'
        & (Join-Path $projectRoot 'scripts/database/export-local-db.ps1') -OutputFile $dumpFile
    }
    if (-not (Test-Path -LiteralPath $dumpFile -PathType Leaf) -or (Get-Item $dumpFile).Length -eq 0) {
        throw 'The local database snapshot was not created.'
    }
}

$buildParameters = @{}
if (-not $SkipDatabase) { $buildParameters['IncludeDatabaseDump'] = $true }
if (-not $OnlineOnly) { $buildParameters['BundleOfflineRuntime'] = $true }
& (Join-Path $projectRoot 'scripts/build-server-package.ps1') @buildParameters
if ($LASTEXITCODE -ne 0) { throw 'The server package build failed.' }

Write-Host "`nDeployment package is ready:" -ForegroundColor Green
Write-Host (Join-Path $projectRoot 'dist-deploy/ContractMind-Server.zip')
if (-not $OnlineOnly) {
    Write-Host 'The package includes offline installers and Python wheels for a server without development tools.'
}
