param(
    [string]$HostName = '127.0.0.1',
    [int]$Port = 3306,
    [string]$Database = 'smart_contract_review',
    [string]$User = 'root',
    [string]$SqlFile = '',
    [ValidateSet('Prompt', 'Stop', 'Merge', 'Replace')]
    [string]$ExistingAction = 'Prompt'
)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'common.ps1')
$projectRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
Assert-MySqlName $Database 'Database'
Assert-MySqlName $User 'User'
$mysql = Resolve-MySqlTool 'mysql'

if (-not $SqlFile) {
    $developmentDump = Join-Path $projectRoot "deploy/database/$Database.sql"
    $packagedDump = Join-Path $projectRoot "database/$Database.sql"
    $SqlFile = if (Test-Path -LiteralPath $packagedDump -PathType Leaf) {
        $packagedDump
    }
    else {
        $developmentDump
    }
}
$resolvedSql = [IO.Path]::GetFullPath($SqlFile)
if (-not (Test-Path -LiteralPath $resolvedSql -PathType Leaf)) {
    throw "SQL file was not found: $resolvedSql"
}

Write-Host "Preparing to import $resolvedSql into ${HostName}:$Port/$Database"
Use-MySqlPassword {
    $connection = @("--host=$HostName", "--port=$Port", "--user=$User", '--default-character-set=utf8mb4')
    $exists = & $mysql @connection '--batch' '--skip-column-names' `
        "--execute=SELECT SCHEMA_NAME FROM INFORMATION_SCHEMA.SCHEMATA WHERE SCHEMA_NAME='$Database';"
    if ($LASTEXITCODE -ne 0) { throw 'Unable to query the target MySQL server.' }

    $action = $ExistingAction
    if ($exists -and $action -eq 'Prompt') {
        Write-Warning "Database $Database already exists. Importing may conflict with existing records."
        $answer = Read-Host 'Type MERGE to keep existing data, REPLACE to drop/recreate it, or press Enter to cancel'
        $action = if ($answer -eq 'MERGE') { 'Merge' } elseif ($answer -eq 'REPLACE') { 'Replace' } else { 'Stop' }
    }
    if ($exists -and $action -eq 'Stop') {
        throw 'Import cancelled; the existing database was not changed.'
    }
    if ($exists -and $action -eq 'Replace') {
        & $mysql @connection "--execute=DROP DATABASE ``$Database``; CREATE DATABASE ``$Database`` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
        if ($LASTEXITCODE -ne 0) { throw 'Failed to replace the target database.' }
    }
    elseif (-not $exists) {
        & $mysql @connection "--execute=CREATE DATABASE ``$Database`` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
        if ($LASTEXITCODE -ne 0) { throw 'Failed to create the target database.' }
    }

    $arguments = @($connection + "--database=$Database")
    $process = Start-Process -FilePath $mysql -ArgumentList $arguments -NoNewWindow -Wait -PassThru `
        -RedirectStandardInput $resolvedSql
    if ($process.ExitCode -ne 0) { throw "mysql import failed with exit code $($process.ExitCode)." }
}

Write-Host "Database import completed: ${HostName}:$Port/$Database"
Write-Host 'The imported server database is an independent snapshot and will not synchronize with the local database.'
