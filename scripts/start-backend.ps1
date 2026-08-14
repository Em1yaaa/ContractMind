param([int]$QwenTimeoutSeconds = 120)
. (Join-Path $PSScriptRoot 'contractmind-common.ps1')
$root = Get-ContractMindRoot
Import-ContractMindEnv -Root $root
Set-ContractMindProcessPaths -Root $root | Out-Null
$port = Get-EnvInt 'BACKEND_PORT' 8080
try {
    $status = (Invoke-WebRequest -Uri "http://127.0.0.1:$port/actuator/health" -UseBasicParsing -TimeoutSec 3).StatusCode
    if ($status -eq 200) { Write-Host "Backend already healthy on port $port"; exit 0 }
} catch { Assert-PortAvailable -Port $port -Purpose 'Spring Boot backend' }
if (-not (Get-Command mvn.cmd -ErrorAction SilentlyContinue)) { throw 'mvn.cmd was not found. Existing Maven configuration was not changed.' }
$mavenRepository = if ($env:MAVEN_REPO_LOCAL) { $env:MAVEN_REPO_LOCAL } else { 'D:\DveSoftWare\Maven\repository' }
if (-not [System.IO.Path]::GetFullPath($mavenRepository).StartsWith('D:\', [System.StringComparison]::OrdinalIgnoreCase)) {
    throw "Maven local repository must be on D drive: $mavenRepository"
}
$env:MYSQL_HOST = 'localhost'
$env:RABBITMQ_HOST = 'localhost'
$env:MINIO_ENDPOINT = 'http://localhost:' + (Get-EnvInt 'MINIO_API_PORT' 9000)
$env:AI_SERVICE_BASE_URL = 'http://localhost:' + (Get-EnvInt 'AI_SERVICE_PORT' 8000)
$env:OCR_SERVICE_BASE_URL = $env:AI_SERVICE_BASE_URL
$env:QWEN_TIMEOUT_SECONDS = [string]$QwenTimeoutSeconds
Write-Host "QWEN_API_KEY loaded=$(-not [string]::IsNullOrWhiteSpace($env:QWEN_API_KEY))"
Write-Host 'Using process-only Windows host service addresses (localhost).'
Write-Host "Using process-only Qwen timeout: $QwenTimeoutSeconds seconds"
$process = Start-ContractMindProcess -Component 'backend' -FilePath 'mvn.cmd' `
    -ArgumentList @("-Dmaven.repo.local=$mavenRepository",'spring-boot:run') -WorkingDirectory (Join-Path $root 'backend')
Wait-ContractMindStartup -Component 'backend' -Process $process -Uri "http://127.0.0.1:$port/actuator/health" -TimeoutSeconds 90
Write-Host "Backend started: PID $($process.Id), http://127.0.0.1:$port"
