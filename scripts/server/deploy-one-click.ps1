[CmdletBinding()]
param(
    [switch]$CheckOnly,
    [switch]$Offline,
    [switch]$SkipDatabaseImport,
    [switch]$NoStart,
    [string]$PublicServerIp = ''
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$script:ProjectRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$script:InstallerRoot = Join-Path $script:ProjectRoot 'installers'
$script:RuntimeRoot = Join-Path $env:ProgramData 'ContractMind/runtime'
$script:EnvironmentFile = Join-Path $script:ProjectRoot '.env.server'
$script:ServerPython = Join-Path $script:ProjectRoot '.venv-server/Scripts/python.exe'
$script:MySqlWasCreated = $false
$script:GeneratedAdminPassword = ''
$script:RebootRecommended = $false
$script:TranscriptStarted = $false

function Write-Step([string]$Message) {
    Write-Host "`n==> $Message" -ForegroundColor Cyan
}

function Test-IsAdministrator {
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = New-Object Security.Principal.WindowsPrincipal($identity)
    return $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Restart-Elevated {
    $arguments = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', ('"{0}"' -f $PSCommandPath))
    if ($Offline) { $arguments += '-Offline' }
    if ($SkipDatabaseImport) { $arguments += '-SkipDatabaseImport' }
    if ($NoStart) { $arguments += '-NoStart' }
    if ($PublicServerIp) { $arguments += @('-PublicServerIp', $PublicServerIp) }
    $process = Start-Process -FilePath 'powershell.exe' -Verb RunAs -WorkingDirectory $script:ProjectRoot `
        -ArgumentList ($arguments -join ' ') -Wait -PassThru
    return $process.ExitCode
}

function Update-ProcessPath {
    $machine = [Environment]::GetEnvironmentVariable('Path', 'Machine')
    $user = [Environment]::GetEnvironmentVariable('Path', 'User')
    $env:Path = "$machine;$user"
}

function Test-TcpPort([string]$HostName, [int]$Port, [int]$TimeoutMilliseconds = 2000) {
    $client = New-Object Net.Sockets.TcpClient
    try {
        $async = $client.BeginConnect($HostName, $Port, $null, $null)
        if (-not $async.AsyncWaitHandle.WaitOne($TimeoutMilliseconds, $false)) { return $false }
        $client.EndConnect($async)
        return $true
    }
    catch { return $false }
    finally { $client.Close() }
}

function Wait-TcpPort([string]$HostName, [int]$Port, [int]$Attempts = 60) {
    for ($attempt = 0; $attempt -lt $Attempts; $attempt++) {
        if (Test-TcpPort $HostName $Port) { return }
        Start-Sleep -Milliseconds 500
    }
    throw "Timed out waiting for ${HostName}:$Port."
}

function Assert-ApplicationPortsFree {
    foreach ($port in @(5174, 8001)) {
        $listener = Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue
        if (-not $listener) { continue }
        $owner = Get-Process -Id $listener[0].OwningProcess -ErrorAction SilentlyContinue
        $ownerName = if ($owner) { $owner.ProcessName } else { 'unknown' }
        throw "Port $port is occupied by $ownerName (PID $($listener[0].OwningProcess)). The process was not stopped."
    }
}

function Get-RandomSecret([int]$Length = 40) {
    $alphabet = 'ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789'
    $bytes = New-Object byte[] $Length
    $generator = [Security.Cryptography.RandomNumberGenerator]::Create()
    try { $generator.GetBytes($bytes) }
    finally { $generator.Dispose() }
    $builder = New-Object Text.StringBuilder
    foreach ($value in $bytes) {
        $null = $builder.Append($alphabet[$value % $alphabet.Length])
    }
    return $builder.ToString()
}

function ConvertFrom-SecureValue([Security.SecureString]$SecureValue) {
    if (-not $SecureValue) { return '' }
    $pointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($SecureValue)
    try { return [Runtime.InteropServices.Marshal]::PtrToStringBSTR($pointer) }
    finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($pointer) }
}

function Read-OptionalSecret([string]$Prompt) {
    return ConvertFrom-SecureValue (Read-Host $Prompt -AsSecureString)
}

function Find-Installer([string]$Pattern) {
    if (-not (Test-Path -LiteralPath $script:InstallerRoot -PathType Container)) { return $null }
    return Get-ChildItem -LiteralPath $script:InstallerRoot -Filter $Pattern -File -ErrorAction SilentlyContinue |
        Sort-Object Name -Descending | Select-Object -First 1
}

function Save-Download([string]$Url, [string]$Name) {
    New-Item -ItemType Directory -Force -Path $script:InstallerRoot | Out-Null
    $destination = Join-Path $script:InstallerRoot $Name
    if (Test-Path -LiteralPath $destination -PathType Leaf) { return $destination }
    if ($Offline) { throw "Offline package is missing $Name in $script:InstallerRoot." }
    Write-Host "Downloading official package: $Name"
    Invoke-WebRequest -Uri $Url -UseBasicParsing -OutFile $destination
    if ((Get-Item -LiteralPath $destination).Length -lt 1MB) {
        throw "Downloaded file is incomplete: $destination"
    }
    return $destination
}

function Assert-TrustedSignature([string]$Path, [string]$SignerPattern) {
    $signature = Get-AuthenticodeSignature -LiteralPath $Path
    if ($signature.Status -ne 'Valid') { throw "Invalid Authenticode signature: $Path ($($signature.Status))." }
    if ($SignerPattern -and $signature.SignerCertificate.Subject -notmatch $SignerPattern) {
        throw "Unexpected signer for $Path`: $($signature.SignerCertificate.Subject)."
    }
}

function Test-Python311([string]$Path) {
    if (-not $Path -or -not (Test-Path -LiteralPath $Path -PathType Leaf)) { return $false }
    & $Path -c "import sys; raise SystemExit(0 if sys.version_info[:2] == (3, 11) and sys.maxsize > 2**32 else 1)" 2>$null
    return $LASTEXITCODE -eq 0
}

function Find-Python311 {
    $candidates = New-Object Collections.Generic.List[string]
    $launcher = Get-Command py.exe -ErrorAction SilentlyContinue
    if ($launcher) {
        try {
            $launched = & $launcher.Source -3.11 -c "import sys; print(sys.executable)" 2>$null
            if ($launched) { $candidates.Add([string]$launched) }
        }
        catch { }
    }
    $python = Get-Command python.exe -ErrorAction SilentlyContinue
    if ($python) { $candidates.Add($python.Source) }
    foreach ($path in @(
        (Join-Path $env:ProgramFiles 'Python311/python.exe'),
        (Join-Path $env:LocalAppData 'Programs/Python/Python311/python.exe')
    )) { $candidates.Add($path) }
    foreach ($candidate in $candidates | Select-Object -Unique) {
        if (Test-Python311 $candidate) { return [IO.Path]::GetFullPath($candidate) }
    }
    return $null
}

function Ensure-VcRuntime {
    $runtime = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64' -ErrorAction SilentlyContinue
    if ($runtime -and $runtime.Installed -eq 1) {
        Write-Host "Visual C++ runtime is ready: $($runtime.Version)"
        return
    }
    Write-Step 'Installing Microsoft Visual C++ x64 runtime'
    $installer = Find-Installer 'VC_redist.x64.exe'
    $path = if ($installer) { $installer.FullName } else {
        Save-Download 'https://aka.ms/vs/17/release/vc_redist.x64.exe' 'VC_redist.x64.exe'
    }
    Assert-TrustedSignature $path 'Microsoft'
    $process = Start-Process -FilePath $path -ArgumentList '/install /quiet /norestart' -Wait -PassThru
    if ($process.ExitCode -notin @(0, 1638, 3010)) { throw "VC++ runtime installation failed: $($process.ExitCode)." }
    if ($process.ExitCode -eq 3010) { $script:RebootRecommended = $true }
}

function Ensure-Python311 {
    $python = Find-Python311
    if ($python) {
        Write-Host "Python 3.11 x64 is ready: $python"
        return $python
    }
    Write-Step 'Installing Python 3.11 x64'
    $installer = Find-Installer 'python-3.11.*-amd64.exe'
    $path = if ($installer) { $installer.FullName } else {
        Save-Download 'https://www.python.org/ftp/python/3.11.9/python-3.11.9-amd64.exe' 'python-3.11.9-amd64.exe'
    }
    Assert-TrustedSignature $path 'Python Software Foundation'
    $process = Start-Process -FilePath $path -ArgumentList '/quiet InstallAllUsers=1 PrependPath=1 Include_test=0 Include_launcher=1' -Wait -PassThru
    if ($process.ExitCode -ne 0) { throw "Python installation failed: $($process.ExitCode)." }
    Update-ProcessPath
    $python = Find-Python311
    if (-not $python) { throw 'Python 3.11 installation completed but python.exe could not be resolved.' }
    return $python
}

function Test-NodeVersion([string]$Path) {
    if (-not $Path) { return $false }
    & $Path -e "const [a,b]=process.versions.node.split('.').map(Number);process.exit(a>22||(a===22&&b>=12)?0:1)" 2>$null
    return $LASTEXITCODE -eq 0
}

function Ensure-NodeIfNeeded {
    $frontendBuild = Join-Path $script:ProjectRoot 'frontend/dist/index.html'
    if (Test-Path -LiteralPath $frontendBuild -PathType Leaf) {
        Write-Host 'Prebuilt frontend found. Node.js is not required on the server.'
        return
    }
    $node = Get-Command node.exe -ErrorAction SilentlyContinue
    if ($node -and (Test-NodeVersion $node.Source) -and (Get-Command npm.cmd -ErrorAction SilentlyContinue)) {
        Write-Host "Node.js is ready: $(& $node.Source --version)"
        return
    }
    Write-Step 'Installing Node.js 24 LTS because the prebuilt frontend is missing'
    $installer = Find-Installer 'node-v*-x64.msi'
    $path = if ($installer) { $installer.FullName } else {
        Save-Download 'https://nodejs.org/dist/v24.21.0/node-v24.21.0-x64.msi' 'node-v24.21.0-x64.msi'
    }
    Assert-TrustedSignature $path 'OpenJS Foundation|Node.js Foundation'
    $process = Start-Process -FilePath 'msiexec.exe' -ArgumentList @('/i', ('"{0}"' -f $path), '/qn', '/norestart') -Wait -PassThru
    if ($process.ExitCode -notin @(0, 3010)) { throw "Node.js installation failed: $($process.ExitCode)." }
    if ($process.ExitCode -eq 3010) { $script:RebootRecommended = $true }
    Update-ProcessPath
    $node = Get-Command node.exe -ErrorAction SilentlyContinue
    if (-not $node -or -not (Test-NodeVersion $node.Source)) { throw 'Node.js installation did not pass the version check.' }
}

function Resolve-MySqlBinary([string]$Name) {
    $command = Get-Command "$Name.exe" -ErrorAction SilentlyContinue
    if ($command) { return $command.Source }
    foreach ($root in @(
        (Join-Path $script:RuntimeRoot 'mysql-8.4.11'),
        (Join-Path $env:ProgramFiles 'MySQL'),
        (Join-Path ${env:ProgramFiles(x86)} 'MySQL')
    )) {
        if (-not $root -or -not (Test-Path -LiteralPath $root -PathType Container)) { continue }
        $match = Get-ChildItem -LiteralPath $root -Filter "$Name.exe" -File -Recurse -ErrorAction SilentlyContinue |
            Select-Object -First 1
        if ($match) { return $match.FullName }
    }
    return $null
}

function Add-MySqlToPath([string]$MySqlExe) {
    $bin = Split-Path -Parent $MySqlExe
    if (($env:Path -split ';') -notcontains $bin) { $env:Path = "$bin;$env:Path" }
}

function Ensure-MySqlArchive {
    $mysql = Resolve-MySqlBinary 'mysql'
    $mysqld = Resolve-MySqlBinary 'mysqld'
    if ($mysql -and $mysqld) {
        Add-MySqlToPath $mysql
        return [pscustomobject]@{ Client = $mysql; Server = $mysqld }
    }

    Write-Step 'Preparing MySQL 8.4 LTS binaries'
    $archive = Find-Installer 'mysql-8.4.*-winx64.zip'
    $archivePath = if ($archive) { $archive.FullName } else {
        Save-Download 'https://cdn.mysql.com/Downloads/MySQL-8.4/mysql-8.4.11-winx64.zip' 'mysql-8.4.11-winx64.zip'
    }
    New-Item -ItemType Directory -Force -Path $script:RuntimeRoot | Out-Null
    $target = Join-Path $script:RuntimeRoot 'mysql-8.4.11'
    if (-not (Test-Path -LiteralPath (Join-Path $target 'bin/mysql.exe') -PathType Leaf)) {
        $staging = Join-Path $script:RuntimeRoot 'mysql-extract'
        if (Test-Path -LiteralPath $staging) { Remove-Item -LiteralPath $staging -Recurse -Force }
        New-Item -ItemType Directory -Force -Path $staging | Out-Null
        Expand-Archive -LiteralPath $archivePath -DestinationPath $staging -Force
        $source = Get-ChildItem -LiteralPath $staging -Directory |
            Where-Object { Test-Path -LiteralPath (Join-Path $_.FullName 'bin/mysql.exe') } |
            Select-Object -First 1
        if (-not $source) { throw 'The MySQL archive does not contain bin/mysql.exe.' }
        if (Test-Path -LiteralPath $target) { Remove-Item -LiteralPath $target -Recurse -Force }
        Move-Item -LiteralPath $source.FullName -Destination $target
        Remove-Item -LiteralPath $staging -Recurse -Force
    }
    $mysql = Join-Path $target 'bin/mysql.exe'
    $mysqld = Join-Path $target 'bin/mysqld.exe'
    Assert-TrustedSignature $mysqld 'Oracle'
    Add-MySqlToPath $mysql
    return [pscustomobject]@{ Client = $mysql; Server = $mysqld }
}

function Ensure-MySqlServer {
    $binaries = Ensure-MySqlArchive
    if (Test-TcpPort '127.0.0.1' 3306) {
        Write-Host 'An existing MySQL service is reachable on 127.0.0.1:3306 and will be reused.'
        return $binaries.Client
    }
    $listener = Get-NetTCPConnection -State Listen -LocalPort 3306 -ErrorAction SilentlyContinue
    if ($listener) { throw 'Port 3306 is occupied but does not accept MySQL TCP connections.' }

    Write-Step 'Installing an isolated ContractMind MySQL Windows service'
    $serviceName = 'ContractMindMySQL84'
    $service = Get-Service -Name $serviceName -ErrorAction SilentlyContinue
    $dataRoot = Join-Path $env:ProgramData 'ContractMind/mysql-data'
    $configRoot = Join-Path $env:ProgramData 'ContractMind'
    $configPath = Join-Path $configRoot 'mysql.ini'
    New-Item -ItemType Directory -Force -Path $configRoot | Out-Null
    $baseRoot = Split-Path -Parent (Split-Path -Parent $binaries.Server)
    $baseUnix = $baseRoot.Replace('\', '/')
    $dataUnix = $dataRoot.Replace('\', '/')
    Set-Content -LiteralPath $configPath -Encoding ASCII -Value @(
        '[mysqld]',
        "basedir=$baseUnix",
        "datadir=$dataUnix",
        'port=3306',
        'bind-address=127.0.0.1',
        'mysqlx=0',
        'character-set-server=utf8mb4',
        'collation-server=utf8mb4_0900_ai_ci',
        'lower_case_table_names=1',
        '[client]',
        'port=3306',
        'default-character-set=utf8mb4'
    )
    if (-not (Test-Path -LiteralPath (Join-Path $dataRoot 'mysql') -PathType Container)) {
        New-Item -ItemType Directory -Force -Path $dataRoot | Out-Null
        & $binaries.Server "--defaults-file=$configPath" --initialize-insecure --console
        if ($LASTEXITCODE -ne 0) { throw 'MySQL data directory initialization failed.' }
    }
    if (-not $service) {
        & $binaries.Server --install $serviceName "--defaults-file=$configPath"
        if ($LASTEXITCODE -ne 0) { throw 'MySQL Windows service registration failed.' }
    }
    $service = Get-Service -Name $serviceName
    if ($service.Status -ne 'Running') { Start-Service -Name $serviceName }
    Wait-TcpPort '127.0.0.1' 3306
    $script:MySqlWasCreated = $true
    return $binaries.Client
}

function Read-EnvironmentFile([string]$Path) {
    $values = @{}
    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) { return $values }
    foreach ($rawLine in Get-Content -LiteralPath $Path -Encoding UTF8) {
        $line = $rawLine.Trim()
        if (-not $line -or $line.StartsWith('#')) { continue }
        $separator = $line.IndexOf('=')
        if ($separator -lt 1) { continue }
        $name = $line.Substring(0, $separator).Trim()
        $value = $line.Substring($separator + 1).Trim().Trim('"').Trim("'")
        $values[$name] = $value
    }
    return $values
}

function Set-EnvironmentValue([string]$Path, [string]$Name, [string]$Value) {
    if ($Value -match '[\r\n]') { throw "Environment value $Name contains a newline." }
    $content = Get-Content -LiteralPath $Path -Raw -Encoding UTF8
    $escapedName = [regex]::Escape($Name)
    if ($content -match "(?m)^${escapedName}=") {
        $content = [regex]::Replace($content, "(?m)^${escapedName}=.*$", "$Name=$Value")
    }
    else {
        $content = $content.TrimEnd() + "`r`n$Name=$Value`r`n"
    }
    Set-Content -LiteralPath $Path -Value $content -Encoding UTF8
}

function Get-DefaultServerIp {
    $address = Get-NetIPConfiguration -ErrorAction SilentlyContinue |
        Where-Object { $_.IPv4DefaultGateway -and $_.IPv4Address } |
        ForEach-Object { $_.IPv4Address.IPAddress } |
        Where-Object { $_ -and $_ -notlike '127.*' -and $_ -notlike '169.254.*' } |
        Select-Object -First 1
    if ($address) { return [string]$address }
    return '172.22.11.11'
}

function Protect-SecretFile([string]$Path) {
    try {
        & icacls.exe $Path /inheritance:r /grant:r '*S-1-5-32-544:(F)' '*S-1-5-18:(F)' | Out-Null
    }
    catch { Write-Warning "Could not restrict ACL for $Path`: $($_.Exception.Message)" }
}

function Ensure-ServerConfiguration {
    $configured = Test-Path -LiteralPath $script:EnvironmentFile -PathType Leaf
    if ($configured) {
        $raw = Get-Content -LiteralPath $script:EnvironmentFile -Raw -Encoding UTF8
        if ($raw -match 'CHANGE_ME') { $configured = $false }
    }
    if (-not $configured) {
        Write-Step 'Creating the server environment configuration'
        $template = Join-Path $script:ProjectRoot '.env.server.example'
        if (-not (Test-Path -LiteralPath $template -PathType Leaf)) { throw '.env.server.example is missing.' }
        Copy-Item -LiteralPath $template -Destination $script:EnvironmentFile -Force

        $detectedIp = if ($PublicServerIp) { $PublicServerIp } else { Get-DefaultServerIp }
        $enteredIp = Read-Host "Campus server IPv4 address [$detectedIp]"
        $serverIp = if ($enteredIp) { $enteredIp.Trim() } else { $detectedIp }
        $parsedIp = $null
        if (-not [Net.IPAddress]::TryParse($serverIp, [ref]$parsedIp) -or
            $parsedIp.AddressFamily -ne [Net.Sockets.AddressFamily]::InterNetwork) {
            throw "Invalid IPv4 address: $serverIp"
        }

        $adminPassword = Read-OptionalSecret 'Demo administrator password (leave blank to generate)'
        if (-not $adminPassword) {
            $adminPassword = Get-RandomSecret 16
            $script:GeneratedAdminPassword = $adminPassword
        }
        $qwenKey = Read-OptionalSecret 'Qwen API key (leave blank to deploy in Mock mode)'
        $provider = if ($qwenKey) { 'qwen' } else { 'mock' }
        $model = 'qwen3.8-max'
        if ($qwenKey) {
            $enteredModel = Read-Host "Qwen model ID [$model]"
            if ($enteredModel) { $model = $enteredModel.Trim() }
        }

        Set-EnvironmentValue $script:EnvironmentFile 'PUBLIC_SERVER_IP' $serverIp
        Set-EnvironmentValue $script:EnvironmentFile 'DB_PASSWORD' (Get-RandomSecret 40)
        Set-EnvironmentValue $script:EnvironmentFile 'JWT_SECRET_KEY' (Get-RandomSecret 64)
        Set-EnvironmentValue $script:EnvironmentFile 'DEMO_ADMIN_PASSWORD' $adminPassword
        Set-EnvironmentValue $script:EnvironmentFile 'LLM_PROVIDER' $provider
        Set-EnvironmentValue $script:EnvironmentFile 'QWEN_API_KEY' $qwenKey
        Set-EnvironmentValue $script:EnvironmentFile 'QWEN_MODEL' $model
        Set-EnvironmentValue $script:EnvironmentFile 'CORS_ORIGINS' `
            "http://${serverIp}:5174,http://127.0.0.1:5174,http://localhost:5174"
        Set-EnvironmentValue $script:EnvironmentFile 'VITE_API_BASE_URL' "http://${serverIp}:8001/api/v1"
        Protect-SecretFile $script:EnvironmentFile
        if ($script:GeneratedAdminPassword) {
            $accessFile = Join-Path $script:ProjectRoot 'storage/server-access.txt'
            New-Item -ItemType Directory -Force -Path (Split-Path -Parent $accessFile) | Out-Null
            Set-Content -LiteralPath $accessFile -Encoding UTF8 -Value @(
                'ContractMind server administrator account',
                'Username: admin',
                "Password: $($script:GeneratedAdminPassword)",
                'This file is restricted to local administrators. Delete it after recording the credential.'
            )
            Protect-SecretFile $accessFile
        }
    }
    elseif ($PublicServerIp) {
        Set-EnvironmentValue $script:EnvironmentFile 'PUBLIC_SERVER_IP' $PublicServerIp
        Set-EnvironmentValue $script:EnvironmentFile 'CORS_ORIGINS' `
            "http://${PublicServerIp}:5174,http://127.0.0.1:5174,http://localhost:5174"
        Set-EnvironmentValue $script:EnvironmentFile 'VITE_API_BASE_URL' "http://${PublicServerIp}:8001/api/v1"
    }
    return Read-EnvironmentFile $script:EnvironmentFile
}

function ConvertTo-MySqlLiteral([string]$Value) {
    return $Value.Replace('\', '\\').Replace("'", "\'")
}

function Invoke-MySqlQuery(
    [string]$MySqlExe,
    [string]$User,
    [string]$Password,
    [string]$Query,
    [switch]$AllowFailure
) {
    $previous = $env:MYSQL_PWD
    try {
        $env:MYSQL_PWD = $Password
        $output = & $MySqlExe '--host=127.0.0.1' '--port=3306' "--user=$User" `
            '--default-character-set=utf8mb4' '--batch' '--skip-column-names' "--execute=$Query" 2>&1
        $exitCode = $LASTEXITCODE
        if ($exitCode -ne 0 -and -not $AllowFailure) {
            throw "MySQL command failed with exit code $exitCode`: $($output -join ' ')"
        }
        return [pscustomobject]@{ Passed = $exitCode -eq 0; Output = @($output) }
    }
    finally {
        if ($null -eq $previous) { Remove-Item Env:MYSQL_PWD -ErrorAction SilentlyContinue }
        else { $env:MYSQL_PWD = $previous }
    }
}

function Initialize-ApplicationDatabase([string]$MySqlExe, [hashtable]$Configuration) {
    Write-Step 'Preparing the independent server database and application account'
    foreach ($name in @('DB_NAME', 'DB_USER', 'DB_PASSWORD')) {
        if (-not $Configuration.ContainsKey($name) -or -not $Configuration[$name]) {
            throw "Missing $name in .env.server."
        }
    }
    $database = [string]$Configuration.DB_NAME
    $appUser = [string]$Configuration.DB_USER
    $appPassword = [string]$Configuration.DB_PASSWORD
    if ($database -notmatch '^[A-Za-z0-9_]+$' -or $appUser -notmatch '^[A-Za-z0-9_]+$') {
        throw 'DB_NAME and DB_USER may contain only letters, numbers, and underscores.'
    }

    $appProbe = Invoke-MySqlQuery $MySqlExe $appUser $appPassword 'SELECT 1;' -AllowFailure
    if ($appProbe.Passed) {
        Write-Host 'The ContractMind MySQL account is already usable; existing data will be preserved.'
        $exists = Invoke-MySqlQuery $MySqlExe $appUser $appPassword `
            "SELECT SCHEMA_NAME FROM INFORMATION_SCHEMA.SCHEMATA WHERE SCHEMA_NAME='$database';"
        return -not [string]::IsNullOrWhiteSpace(($exists.Output -join ''))
    }

    $rootPassword = ''
    if (-not $script:MySqlWasCreated) {
        $rootPassword = Read-OptionalSecret 'Existing MySQL root password'
    }
    $rootProbe = Invoke-MySqlQuery $MySqlExe 'root' $rootPassword 'SELECT 1;' -AllowFailure
    if (-not $rootProbe.Passed) { throw 'Unable to authenticate as MySQL root. No database was modified.' }
    $exists = Invoke-MySqlQuery $MySqlExe 'root' $rootPassword `
        "SELECT SCHEMA_NAME FROM INFORMATION_SCHEMA.SCHEMATA WHERE SCHEMA_NAME='$database';"
    $databaseExisted = -not [string]::IsNullOrWhiteSpace(($exists.Output -join ''))
    $escapedPassword = ConvertTo-MySqlLiteral $appPassword
    $query = @(
        "CREATE DATABASE IF NOT EXISTS ``$database`` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;",
        "CREATE USER IF NOT EXISTS '$appUser'@'127.0.0.1' IDENTIFIED BY '$escapedPassword';",
        "ALTER USER '$appUser'@'127.0.0.1' IDENTIFIED BY '$escapedPassword';",
        "GRANT ALL PRIVILEGES ON ``$database``.* TO '$appUser'@'127.0.0.1';",
        'FLUSH PRIVILEGES;'
    ) -join ' '
    $null = Invoke-MySqlQuery $MySqlExe 'root' $rootPassword $query

    if ($script:MySqlWasCreated) {
        $generatedRootPassword = Get-RandomSecret 48
        $escapedRootPassword = ConvertTo-MySqlLiteral $generatedRootPassword
        $null = Invoke-MySqlQuery $MySqlExe 'root' '' `
            "ALTER USER 'root'@'localhost' IDENTIFIED BY '$escapedRootPassword'; FLUSH PRIVILEGES;"
        $credentialFile = Join-Path $script:ProjectRoot 'storage/server-mysql-admin.txt'
        Set-Content -LiteralPath $credentialFile -Encoding UTF8 -Value @(
            'ContractMind managed MySQL administrator credential',
            'User: root',
            "Password: $generatedRootPassword",
            'Service: ContractMindMySQL84',
            'This file is restricted to local administrators. Store a protected backup.'
        )
        Protect-SecretFile $credentialFile
    }

    $appCheck = Invoke-MySqlQuery $MySqlExe $appUser $appPassword 'SELECT 1;' -AllowFailure
    if (-not $appCheck.Passed) { throw 'The ContractMind MySQL application account could not be verified.' }
    return $databaseExisted
}

function Import-DatabaseSnapshot(
    [string]$MySqlExe,
    [hashtable]$Configuration,
    [bool]$DatabaseExisted
) {
    if ($SkipDatabaseImport -or $DatabaseExisted) {
        if ($DatabaseExisted) { Write-Host 'Existing server database detected; snapshot import was skipped.' }
        return
    }
    $dump = Join-Path $script:ProjectRoot 'database/smart_contract_review.sql'
    if (-not (Test-Path -LiteralPath $dump -PathType Leaf)) {
        Write-Host 'No database snapshot is included; Alembic will create a clean server database.'
        return
    }
    Write-Step 'Importing the packaged local database snapshot'
    $previous = $env:MYSQL_PWD
    try {
        $env:MYSQL_PWD = [string]$Configuration.DB_PASSWORD
        $arguments = @(
            '--host=127.0.0.1', '--port=3306', "--user=$($Configuration.DB_USER)",
            '--default-character-set=utf8mb4', "--database=$($Configuration.DB_NAME)"
        )
        $process = Start-Process -FilePath $MySqlExe -ArgumentList $arguments -NoNewWindow -Wait -PassThru `
            -RedirectStandardInput $dump
        if ($process.ExitCode -ne 0) { throw "Database snapshot import failed: $($process.ExitCode)." }
    }
    finally {
        if ($null -eq $previous) { Remove-Item Env:MYSQL_PWD -ErrorAction SilentlyContinue }
        else { $env:MYSQL_PWD = $previous }
    }
}

function Show-EnvironmentReport {
    $python = Find-Python311
    $node = Get-Command node.exe -ErrorAction SilentlyContinue
    $mysql = Resolve-MySqlBinary 'mysql'
    $report = @(
        [pscustomobject]@{ Item = 'Administrator'; Ready = (Test-IsAdministrator); Detail = [Security.Principal.WindowsIdentity]::GetCurrent().Name },
        [pscustomobject]@{ Item = 'Python 3.11 x64'; Ready = [bool]$python; Detail = if ($python) { $python } else { 'will be installed' } },
        [pscustomobject]@{ Item = 'Prebuilt frontend'; Ready = (Test-Path (Join-Path $script:ProjectRoot 'frontend/dist/index.html')); Detail = 'Node.js is optional when ready' },
        [pscustomobject]@{ Item = 'Node.js'; Ready = [bool]$node; Detail = if ($node) { & $node.Source --version } else { 'optional with prebuilt frontend' } },
        [pscustomobject]@{ Item = 'MySQL client'; Ready = [bool]$mysql; Detail = if ($mysql) { $mysql } else { 'will be prepared' } },
        [pscustomobject]@{ Item = 'MySQL 3306'; Ready = (Test-TcpPort '127.0.0.1' 3306); Detail = 'existing service is reused when present' },
        [pscustomobject]@{ Item = '.env.server'; Ready = (Test-Path $script:EnvironmentFile); Detail = $script:EnvironmentFile },
        [pscustomobject]@{ Item = 'Database snapshot'; Ready = (Test-Path (Join-Path $script:ProjectRoot 'database/smart_contract_review.sql')); Detail = 'optional' }
    )
    $report | Format-Table -AutoSize
}

if ($CheckOnly) {
    Show-EnvironmentReport
    exit 0
}

if (-not (Test-IsAdministrator)) {
    Write-Host 'Administrator permission is required. Opening the UAC prompt...'
    $elevatedExitCode = Restart-Elevated
    exit $elevatedExitCode
}

New-Item -ItemType Directory -Force -Path (Join-Path $script:ProjectRoot 'logs'), $script:InstallerRoot | Out-Null
try {
    Start-Transcript -Path (Join-Path $script:ProjectRoot 'logs/server-deployment.log') -Append | Out-Null
    $script:TranscriptStarted = $true
}
catch { Write-Warning 'Deployment transcript could not be started.' }

try {
    Write-Host 'ContractMind one-click campus server deployment' -ForegroundColor Green
    Write-Host "Project: $script:ProjectRoot"
    Write-Host 'Application ports: frontend 5174, backend 8001; existing 5173/8000 services are untouched.'

    $stateFile = Join-Path $script:ProjectRoot 'storage/temp/server-services.json'
    if (Test-Path -LiteralPath $stateFile -PathType Leaf) {
        Write-Step 'Stopping previously managed ContractMind processes before deployment'
        & (Join-Path $PSScriptRoot 'stop-all.ps1')
    }
    Assert-ApplicationPortsFree
    Ensure-VcRuntime
    $python = Ensure-Python311
    Ensure-NodeIfNeeded
    $mysql = Ensure-MySqlServer
    $configuration = Ensure-ServerConfiguration
    $databaseExisted = Initialize-ApplicationDatabase $mysql $configuration
    Import-DatabaseSnapshot $mysql $configuration $databaseExisted

    Write-Step 'Installing isolated application dependencies and applying migrations'
    $setupParameters = @{ PythonExe = $python }
    if ($Offline) { $setupParameters['Offline'] = $true }
    & (Join-Path $PSScriptRoot 'setup-server.ps1') @setupParameters

    Write-Step 'Creating the ContractMind firewall rules'
    & (Join-Path $PSScriptRoot 'setup-firewall.ps1')

    if (-not $NoStart) {
        Write-Step 'Starting ContractMind and running health checks'
        & (Join-Path $PSScriptRoot 'start-all.ps1')
        & (Join-Path $PSScriptRoot 'check-server.ps1')
    }

    $configuration = Read-EnvironmentFile $script:EnvironmentFile
    Write-Host "`nDeployment completed successfully." -ForegroundColor Green
    Write-Host "Campus URL: http://$($configuration.PUBLIC_SERVER_IP):5174"
    Write-Host "Swagger:    http://$($configuration.PUBLIC_SERVER_IP):8001/docs"
    Write-Host "Admin user: $($configuration.DEMO_ADMIN_USERNAME)"
    if ($script:GeneratedAdminPassword) {
        Write-Host 'The generated admin password is stored in storage/server-access.txt.' -ForegroundColor Yellow
    }
    if ($script:MySqlWasCreated) {
        Write-Host 'A dedicated MySQL service was installed: ContractMindMySQL84'
        Write-Host 'Its generated administrator credential is in storage/server-mysql-admin.txt.'
    }
    if ($script:RebootRecommended) {
        Write-Warning 'An installer requested a Windows restart. Restart the server after the demonstration window.'
    }
}
catch {
    Write-Host "`nDeployment failed: $($_.Exception.Message)" -ForegroundColor Red
    Write-Host 'See logs/server-deployment.log and the server stdout/stderr logs.'
    exit 1
}
finally {
    if ($script:TranscriptStarted) { try { Stop-Transcript | Out-Null } catch { } }
}
