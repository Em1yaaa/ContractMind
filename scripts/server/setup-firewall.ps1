#Requires -RunAsAdministrator
param([ValidateSet('Domain', 'Private', 'Domain,Private', 'Any')][string]$Profile = 'Domain,Private')

$ErrorActionPreference = 'Stop'
$profiles = if ($Profile -eq 'Domain,Private') { @('Domain', 'Private') } else { @($Profile) }
$rules = @(
    @{ Name = 'ContractMind Frontend'; Port = 5174 },
    @{ Name = 'ContractMind Backend'; Port = 8001 }
)
foreach ($rule in $rules) {
    $existing = Get-NetFirewallRule -DisplayName $rule.Name -ErrorAction SilentlyContinue
    if ($existing) {
        Write-Host "Firewall rule already exists and was left unchanged: $($rule.Name)"
        continue
    }
    New-NetFirewallRule -DisplayName $rule.Name -Direction Inbound -Action Allow -Protocol TCP `
        -LocalPort $rule.Port -Profile $profiles | Out-Null
    Write-Host "Created firewall rule: $($rule.Name), TCP $($rule.Port), profile $Profile"
}
Write-Host 'No rule was created for MySQL 3306, Neo4j 7687, frontend 5173, or backend 8000.'
