param(
    [string]$HostName = '127.0.0.1',
    [int]$Port = 3306,
    [string]$Database = 'smart_contract_review',
    [string]$User = 'scr',
    [string]$OutputFile = ''
)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'common.ps1')
$projectRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
Assert-MySqlName $Database 'Database'
Assert-MySqlName $User 'User'
$mysqldump = Resolve-MySqlTool 'mysqldump'

if (-not $OutputFile) {
    $outputDirectory = Join-Path $projectRoot 'deploy/database'
    New-Item -ItemType Directory -Force -Path $outputDirectory | Out-Null
    $OutputFile = Join-Path $outputDirectory "$Database.sql"
}
$resolvedOutput = [IO.Path]::GetFullPath($OutputFile)
New-Item -ItemType Directory -Force -Path (Split-Path -Parent $resolvedOutput) | Out-Null

Write-Host "Exporting $Database from ${HostName}:$Port to $resolvedOutput"
Use-MySqlPassword {
    & $mysqldump `
        "--host=$HostName" `
        "--port=$Port" `
        "--user=$User" `
        '--default-character-set=utf8mb4' `
        '--single-transaction' `
        '--quick' `
        '--routines' `
        '--triggers' `
        '--events' `
        '--hex-blob' `
        '--no-tablespaces' `
        '--set-gtid-purged=OFF' `
        "--result-file=$resolvedOutput" `
        $Database
    if ($LASTEXITCODE -ne 0) { throw "mysqldump failed with exit code $LASTEXITCODE." }
}

if (-not (Test-Path -LiteralPath $resolvedOutput) -or (Get-Item -LiteralPath $resolvedOutput).Length -eq 0) {
    throw 'Database export did not create a non-empty SQL file.'
}
Write-Host "Database export completed: $resolvedOutput"
Write-Host 'This is a one-time snapshot. The local and server databases remain independent.'
Write-Warning 'MySQL does not contain uploaded contract files or generated reports. Copy desensitized storage separately only when historical file access is required.'
