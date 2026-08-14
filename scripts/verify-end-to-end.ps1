param([string]$BaseUrl = 'http://127.0.0.1:8080')

. (Join-Path $PSScriptRoot 'contractmind-common.ps1')
$root = Get-ContractMindRoot
Import-ContractMindEnv -Root $root
Set-ContractMindProcessPaths -Root $root | Out-Null

$failures = [System.Collections.Generic.List[string]]::new()
function Assert-Equal {
    param([string]$Name, $Actual, $Expected)
    if ($Actual -eq $Expected) { Write-Host "[OK] $Name=$Actual" }
    else { $failures.Add("$Name expected $Expected but was $Actual") }
}

$loginBody = @{
    username = $env:INITIAL_ADMIN_USERNAME
    password = $env:INITIAL_ADMIN_PASSWORD
} | ConvertTo-Json

try {
    $login = Invoke-RestMethod -Method Post -Uri "$BaseUrl/api/auth/login" `
        -ContentType 'application/json' -Body $loginBody -TimeoutSec 15
} catch {
    throw 'Admin login failed. INITIAL_ADMIN_PASSWORD only initializes a new account and may differ from the password stored in an existing database.'
}

if ([string]::IsNullOrWhiteSpace($login.accessToken)) { $failures.Add('Login response did not contain accessToken') }
$headers = @{ Authorization = "Bearer $($login.accessToken)" }
$me = Invoke-RestMethod -Uri "$BaseUrl/api/auth/me" -Headers $headers -TimeoutSec 15
Assert-Equal -Name 'authenticated role' -Actual $me.roleCode -Expected 'ADMIN'

$ping = Invoke-RestMethod -Uri "$BaseUrl/api/admin/ping" -Headers $headers -TimeoutSec 15
Assert-Equal -Name 'admin ping' -Actual $ping.status -Expected 'UP'

try {
    Invoke-WebRequest -Uri "$BaseUrl/api/auth/me" -UseBasicParsing -TimeoutSec 15 | Out-Null
    $failures.Add('Anonymous /api/auth/me unexpectedly succeeded')
} catch {
    Assert-Equal -Name 'anonymous /api/auth/me' -Actual ([int]$_.Exception.Response.StatusCode) -Expected 401
}

$contracts = Invoke-RestMethod -Uri "$BaseUrl/api/contracts?page=1&size=100" -Headers $headers -TimeoutSec 15
Write-Host "[OK] contracts query total=$($contracts.total)"
$audited = @($contracts.records | Where-Object { $_.status -eq 'AUDITED' } | Select-Object -First 1)
if ($audited.Count -eq 0) {
    Write-Host '[SKIP] No AUDITED contract exists; upload and complete one audit for result verification.'
} else {
    $contractId = $audited[0].id
    $status = Invoke-RestMethod -Uri "$BaseUrl/api/contracts/$contractId/audit-status" -Headers $headers -TimeoutSec 15
    $result = Invoke-RestMethod -Uri "$BaseUrl/api/contracts/$contractId/audit-result" -Headers $headers -TimeoutSec 15
    $report = Invoke-WebRequest -Uri "$BaseUrl/api/contracts/$contractId/audit-report" -Headers $headers -UseBasicParsing -TimeoutSec 15
    $graph = Invoke-RestMethod -Uri "$BaseUrl/api/contracts/$contractId/graph" -Headers $headers -TimeoutSec 15
    Assert-Equal -Name 'latest audit status' -Actual $status.status -Expected 'SUCCESS'
    Assert-Equal -Name 'audit report HTTP' -Actual $report.StatusCode -Expected 200
    if (-not $result.classification.typeCode) { $failures.Add('Audit result classification is missing') }
    if (@($result.elements).Count -lt 5) { $failures.Add('Audit result contains fewer than five extracted elements') }
    if (@($graph.nodes).Count -eq 0) { $failures.Add('Contract graph has no nodes') }
    Write-Host "[OK] audit result contractId=$contractId version=$($result.version) elements=$(@($result.elements).Count) risks=$(@($result.risks).Count) graphNodes=$(@($graph.nodes).Count)"
}

if ($failures.Count -gt 0) { throw ($failures -join '; ') }
Write-Host 'ContractMind read-only end-to-end verification passed. No contract, task, feedback, or secret was created or changed.'
