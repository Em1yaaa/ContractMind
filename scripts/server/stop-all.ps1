$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'common.ps1')
if (-not (Test-Path -LiteralPath $ServerStateFile)) {
    Write-Host 'No ContractMind server processes were recorded.'
    return
}

$records = Get-Content -LiteralPath $ServerStateFile -Raw | ConvertFrom-Json
foreach ($record in @($records)) {
    $processInfo = Get-CimInstance Win32_Process -Filter "ProcessId=$([int]$record.pid)" -ErrorAction SilentlyContinue
    $actual = Get-Process -Id ([int]$record.pid) -ErrorAction SilentlyContinue
    if (-not $processInfo -or -not $actual) { continue }
    $sameStart = $actual.StartTime.ToUniversalTime().ToString('o') -eq $record.started
    $sameScript = $processInfo.CommandLine -and $processInfo.CommandLine.Contains([string]$record.script)
    if (-not $sameStart -or -not $sameScript) {
        Write-Warning "Skipped reused or unrelated PID $($record.pid)."
        continue
    }
    & taskkill.exe /PID ([int]$record.pid) /T /F | Out-Null
    Assert-LastExitCode "Stop $($record.name)"
}
Set-Content -LiteralPath $ServerStateFile -Value '[]' -Encoding UTF8
Write-Host 'ContractMind server processes stopped. Other projects were not touched.'
