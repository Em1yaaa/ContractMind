param([int]$HealthTimeoutSeconds = 90)
. (Join-Path $PSScriptRoot 'contractmind-common.ps1')
$root = Get-ContractMindRoot
Import-ContractMindEnv -Root $root
Set-ContractMindProcessPaths -Root $root | Out-Null

if (-not (Get-Command docker -ErrorAction SilentlyContinue)) { throw 'docker command was not found.' }
$running = @(& docker compose --project-directory $root ps --services --filter status=running 2>$null)
$ports = @(
    @{ Service='mysql'; Port=(Get-EnvInt 'MYSQL_EXPOSE_PORT' 3306) },
    @{ Service='rabbitmq'; Port=(Get-EnvInt 'RABBITMQ_PORT' 5672) },
    @{ Service='rabbitmq'; Port=(Get-EnvInt 'RABBITMQ_MANAGEMENT_PORT' 15672) },
    @{ Service='minio'; Port=(Get-EnvInt 'MINIO_API_PORT' 9000) },
    @{ Service='minio'; Port=(Get-EnvInt 'MINIO_CONSOLE_PORT' 9001) }
)
foreach ($item in $ports) {
    if ($running -notcontains $item.Service) { Assert-PortAvailable -Port $item.Port -Purpose $item.Service }
}
& docker compose --project-directory $root up -d mysql rabbitmq minio
if ($LASTEXITCODE -ne 0) { throw "docker compose up failed with exit code $LASTEXITCODE" }

$deadline = [DateTime]::UtcNow.AddSeconds($HealthTimeoutSeconds)
do {
    $unhealthy = @()
    foreach ($name in 'contractmind-mysql','contractmind-rabbitmq','contractmind-minio') {
        $status = (& docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' $name 2>$null)
        if ($status -ne 'healthy') { $unhealthy += "$name=$status" }
    }
    if ($unhealthy.Count -eq 0) { Write-Host 'Infrastructure healthy: MySQL, RabbitMQ, MinIO'; exit 0 }
    Start-Sleep -Seconds 2
} while ([DateTime]::UtcNow -lt $deadline)
throw "Infrastructure health timeout: $($unhealthy -join ', ')"
