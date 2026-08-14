. (Join-Path $PSScriptRoot 'contractmind-common.ps1')
$root = Get-ContractMindRoot
$entries = @(Read-PidRegistry)
if ($entries.Count -eq 0) { Write-Host 'No project application PID is registered.'; exit 0 }

function Get-Descendants([int]$ParentId) {
    $result = [System.Collections.Generic.List[object]]::new()
    $queue = [System.Collections.Generic.Queue[int]]::new()
    $queue.Enqueue($ParentId)
    while ($queue.Count -gt 0) {
        $current = $queue.Dequeue()
        foreach ($child in Get-CimInstance Win32_Process -Filter "ParentProcessId=$current" -ErrorAction SilentlyContinue) {
            $result.Add($child); $queue.Enqueue([int]$child.ProcessId)
        }
    }
    return @($result)
}

foreach ($entry in $entries) {
    if ($entry.projectRoot -ne $root) { Write-Warning "Skipped untrusted registry entry for $($entry.component)"; continue }
    $rootProcess = Get-CimInstance Win32_Process -Filter "ProcessId=$($entry.pid)" -ErrorAction SilentlyContinue
    if (-not $rootProcess) { Write-Host "$($entry.component): PID $($entry.pid) is already stopped"; continue }
    $registered = [DateTime]::Parse($entry.startedAtUtc).ToUniversalTime()
    $actual = if ($rootProcess.CreationDate -is [DateTime]) {
        $rootProcess.CreationDate.ToUniversalTime()
    } else {
        ([Management.ManagementDateTimeConverter]::ToDateTime([string]$rootProcess.CreationDate)).ToUniversalTime()
    }
    if ([Math]::Abs(($actual - $registered).TotalSeconds) -gt 3) {
        Write-Warning "Skipped $($entry.component): PID was reused by another process."
        continue
    }
    $actualPath = [string]$rootProcess.ExecutablePath
    if (-not $entry.executablePath -or -not $actualPath -or
        -not [System.IO.Path]::GetFullPath($actualPath).Equals(
            [System.IO.Path]::GetFullPath([string]$entry.executablePath),
            [System.StringComparison]::OrdinalIgnoreCase)) {
        Write-Warning "Skipped $($entry.component): executable path does not match the trusted registry entry."
        continue
    }
    $descendants = @(Get-Descendants -ParentId ([int]$entry.pid) | Sort-Object { $_.CreationDate } -Descending)
    foreach ($process in $descendants) { Stop-Process -Id $process.ProcessId -ErrorAction SilentlyContinue }
    Stop-Process -Id $entry.pid -ErrorAction SilentlyContinue
    Write-Host "Stopped registered component $($entry.component) (root PID $($entry.pid))."
}
Remove-Item -LiteralPath (Get-PidRegistryPath) -Force -ErrorAction SilentlyContinue
