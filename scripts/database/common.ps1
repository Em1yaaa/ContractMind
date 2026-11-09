$ErrorActionPreference = 'Stop'

function Resolve-MySqlTool([Parameter(Mandatory = $true)][string]$Name) {
    $command = Get-Command "$Name.exe" -ErrorAction SilentlyContinue
    if (-not $command) { $command = Get-Command $Name -ErrorAction SilentlyContinue }
    if ($command) { return $command.Source }

    $roots = @(
        (Join-Path $env:ProgramFiles 'MySQL'),
        (Join-Path ${env:ProgramFiles(x86)} 'MySQL'),
        (Join-Path $env:ProgramFiles 'MariaDB')
    ) | Where-Object { $_ -and (Test-Path -LiteralPath $_) }
    foreach ($root in $roots) {
        $match = Get-ChildItem -LiteralPath $root -Filter "$Name.exe" -File -Recurse -ErrorAction SilentlyContinue |
            Select-Object -First 1
        if ($match) { return $match.FullName }
    }
    throw "$Name was not found. Add the MySQL 8 bin directory to PATH or install MySQL Client."
}

function Use-MySqlPassword([Parameter(Mandatory = $true)][scriptblock]$Action) {
    $securePassword = Read-Host 'MySQL password' -AsSecureString
    $credential = New-Object System.Management.Automation.PSCredential('mysql', $securePassword)
    $plainPassword = $credential.GetNetworkCredential().Password
    $previousPassword = $env:MYSQL_PWD
    try {
        $env:MYSQL_PWD = $plainPassword
        & $Action
    }
    finally {
        if ($null -eq $previousPassword) { Remove-Item Env:MYSQL_PWD -ErrorAction SilentlyContinue }
        else { $env:MYSQL_PWD = $previousPassword }
        $plainPassword = $null
    }
}

function Assert-MySqlName([Parameter(Mandatory = $true)][string]$Value, [string]$Label = 'name') {
    if ($Value -notmatch '^[A-Za-z0-9_]+$') {
        throw "$Label may contain only letters, numbers, and underscores."
    }
}
