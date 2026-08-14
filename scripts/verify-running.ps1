. (Join-Path $PSScriptRoot 'contractmind-common.ps1')
$root = Get-ContractMindRoot
Import-ContractMindEnv -Root $root
Set-ContractMindProcessPaths -Root $root | Out-Null
$failures = [System.Collections.Generic.List[string]]::new()

foreach ($name in 'contractmind-mysql','contractmind-rabbitmq','contractmind-minio') {
    $health = (& docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' $name 2>$null)
    if ($health -eq 'healthy') { Write-Host "[OK] $name healthy" } else { $failures.Add("$name is $health") }
}
$checks = @(
    @{ Name='AI'; Uri=('http://127.0.0.1:' + (Get-EnvInt 'AI_SERVICE_PORT' 8000) + '/health') },
    @{ Name='Backend'; Uri=('http://127.0.0.1:' + (Get-EnvInt 'BACKEND_PORT' 8080) + '/actuator/health') },
    @{ Name='Frontend'; Uri=('http://127.0.0.1:' + (Get-EnvInt 'FRONTEND_PORT' 5173) + '/') }
)
foreach ($check in $checks) {
    try {
        $status = (Invoke-WebRequest -Uri $check.Uri -UseBasicParsing -TimeoutSec 8).StatusCode
        if ($status -eq 200) { Write-Host "[OK] $($check.Name) HTTP 200" } else { $failures.Add("$($check.Name) HTTP $status") }
    } catch { $failures.Add("$($check.Name) unavailable") }
}
$queueLines = @(& docker exec contractmind-rabbitmq rabbitmqctl list_queues -p $env:RABBITMQ_VHOST name consumers --formatter csv 2>$null)
$audit = $queueLines | ConvertFrom-Csv | Where-Object { $_.name -eq 'contract.audit.queue' } | Select-Object -First 1
if ($audit) {
    $consumers = [int]$audit.consumers
    if ($consumers -gt 0) { Write-Host "[OK] contract.audit.queue consumers=$consumers" } else { $failures.Add('contract.audit.queue has no consumer') }
} else { $failures.Add('contract.audit.queue was not found') }
if ($failures.Count -gt 0) { throw ($failures -join '; ') }
Write-Host 'ContractMind runtime verification passed.'
