param([switch]$ConfigOnly)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'common.ps1')
Initialize-ServerEnvironment

$configuration = @(
    [pscustomobject]@{ Setting = 'Environment'; Value = $env:APP_ENV },
    [pscustomobject]@{ Setting = 'Backend'; Value = "$($env:APP_HOST):$($env:APP_PORT)" },
    [pscustomobject]@{ Setting = 'Frontend'; Value = "0.0.0.0:$($env:FRONTEND_PORT)" },
    [pscustomobject]@{ Setting = 'MySQL'; Value = "$($env:DB_HOST):$($env:DB_PORT)/$($env:DB_NAME)" },
    [pscustomobject]@{ Setting = 'Campus URL'; Value = "http://$($env:PUBLIC_SERVER_IP):$($env:FRONTEND_PORT)" },
    [pscustomobject]@{ Setting = 'Frontend API'; Value = $env:VITE_API_BASE_URL }
)
$configuration | Format-Table -AutoSize
if ($ConfigOnly) {
    Write-Host 'Server configuration is valid. Network checks were skipped.'
    return
}

$checks = @()
function Add-TcpCheck([string]$Name, [string]$HostName, [int]$Port) {
    $script:checks += [pscustomobject]@{
        Check = $Name
        Target = "${HostName}:$Port"
        Passed = Test-TcpEndpoint $HostName $Port
    }
}
function Add-HttpCheck([string]$Name, [string]$Url, [string]$Expected) {
    $passed = $false
    try {
        $response = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 5
        $passed = $response.StatusCode -eq 200 -and $response.Content -match $Expected
    }
    catch { $passed = $false }
    $script:checks += [pscustomobject]@{ Check = $Name; Target = $Url; Passed = $passed }
}

Add-TcpCheck 'MySQL local only' '127.0.0.1' 3306
Add-HttpCheck 'Backend local health' "http://127.0.0.1:$($env:APP_PORT)/api/v1/health" '"status":"UP"'
Add-HttpCheck 'Backend campus health' "http://$($env:PUBLIC_SERVER_IP):$($env:APP_PORT)/api/v1/health" '"status":"UP"'
Add-HttpCheck 'Frontend local' "http://127.0.0.1:$($env:FRONTEND_PORT)" 'SmartContractReview'
Add-HttpCheck 'Frontend campus' "http://$($env:PUBLIC_SERVER_IP):$($env:FRONTEND_PORT)" 'SmartContractReview'
$checks | Format-Table -AutoSize
if ($checks.Passed -contains $false) { throw 'One or more server health checks failed.' }
Write-Host 'All ContractMind server checks passed.'
