. (Join-Path $PSScriptRoot 'common.ps1')
$statePath = Join-Path $ProjectRoot 'storage/temp/services.json'
if (-not (Test-Path -LiteralPath $statePath)) { Write-Host 'No script-managed services.'; return }
$records = Get-Content -LiteralPath $statePath -Raw | ConvertFrom-Json
foreach ($record in $records) {
    $process = Get-CimInstance Win32_Process -Filter "ProcessId=$([int]$record.pid)" -ErrorAction SilentlyContinue
    if (-not $process) { continue }
    $actual = Get-Process -Id $record.pid -ErrorAction SilentlyContinue
    if (-not $actual -or $actual.StartTime.ToUniversalTime().ToString('o') -ne $record.started -or -not $process.CommandLine.Contains($record.script)) {
        Write-Warning "Skipped reused PID $($record.pid)."
        continue
    }
    # Only terminate the verified process tree started by this project's start_all script.
    & taskkill.exe /PID $record.pid /T /F | Out-Null
    Assert-ExitCode "Stop $($record.name)"
}
Set-Content -LiteralPath $statePath -Value '[]' -Encoding UTF8
Write-Host 'Script-managed services stopped.'
