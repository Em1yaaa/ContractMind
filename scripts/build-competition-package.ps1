param([switch]$SkipTests)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'contractmind-common.ps1')

$root = Get-ContractMindRoot
Import-ContractMindEnv -Root $root
Set-ContractMindProcessPaths -Root $root | Out-Null
$distRoot = Join-Path $root 'dist'
$package = Join-Path $distRoot 'competition-package'
$zip = Join-Path $distRoot 'ContractMind-competition-package.zip'
$expected = [System.IO.Path]::GetFullPath((Join-Path $root 'dist\competition-package'))
if ([System.IO.Path]::GetFullPath($package) -ne $expected -or -not $expected.StartsWith("$root\dist\", [StringComparison]::OrdinalIgnoreCase)) {
    throw "Unsafe package target: $package"
}
[System.IO.Directory]::CreateDirectory($distRoot) | Out-Null
if (Test-Path -LiteralPath $package) { Remove-Item -LiteralPath $package -Recurse -Force }
if (Test-Path -LiteralPath $zip) { Remove-Item -LiteralPath $zip -Force }

$started = Get-Date
$checks = [System.Collections.Generic.List[string]]::new()
function Invoke-Checked([string]$Name, [scriptblock]$Command) {
    Write-Host "==> $Name"
    & $Command
    if ($LASTEXITCODE -ne 0) { throw "$Name failed with exit code $LASTEXITCODE" }
    $checks.Add("${Name}: PASSED")
}

if (-not $SkipTests) {
    $mavenRepository = if ($env:MAVEN_REPO_LOCAL) { $env:MAVEN_REPO_LOCAL } else { 'D:\DveSoftWare\Maven\repository' }
    if (-not [System.IO.Path]::GetFullPath($mavenRepository).StartsWith('D:\', [System.StringComparison]::OrdinalIgnoreCase)) {
        throw "Maven local repository must be on D drive: $mavenRepository"
    }
    Invoke-Checked 'Backend Maven clean package (includes tests)' { Push-Location (Join-Path $root 'backend'); try { & mvn.cmd "-Dmaven.repo.local=$mavenRepository" clean package } finally { Pop-Location } }
    Invoke-Checked 'AI Service pytest' { Push-Location (Join-Path $root 'ai-service'); try { & .\.venv\Scripts\python.exe -m pytest -p no:cacheprovider } finally { Pop-Location } }
    Invoke-Checked 'AI Service Ruff' { Push-Location (Join-Path $root 'ai-service'); try { & .\.venv\Scripts\python.exe -m ruff check . --no-cache } finally { Pop-Location } }
    Invoke-Checked 'Frontend type-check' { Push-Location (Join-Path $root 'frontend'); try { & npm.cmd run type-check } finally { Pop-Location } }
    Invoke-Checked 'Frontend production build' { Push-Location (Join-Path $root 'frontend'); try { & npm.cmd run build } finally { Pop-Location } }
} else {
    $checks.Add('Automated tests/builds: SKIPPED by explicit -SkipTests')
}
Invoke-Checked 'Docker Compose configuration' { & docker compose --project-directory $root config --quiet }

$excludedDirectoryNames = @(
    '.git','.idea','.vscode','node_modules','target','dist','.venv','__pycache__','.pytest_cache',
    '.ruff_cache','.mypy_cache','.runtime','.paddle','.cache','artifacts','archive','test-data'
)
$excludedFilePatterns = @('.env','.env.*','*.pyc','*.pyo','*.log','*.pid','*.tmp','*.bak','tsconfig*.tsbuildinfo','SHA256SUMS.txt')
$textExtensions = @('.md','.txt','.java','.xml','.yml','.yaml','.json','.ts','.vue','.js','.py','.ps1','.sh','.sql','.conf','.properties','.html','.css')

$secretValues = [System.Collections.Generic.List[string]]::new()
foreach ($name in 'QWEN_API_KEY','JWT_SECRET','INITIAL_ADMIN_PASSWORD','MYSQL_PASSWORD','MYSQL_ROOT_PASSWORD','RABBITMQ_PASSWORD','MINIO_ROOT_PASSWORD','MINIO_SECRET_KEY') {
    $value = [Environment]::GetEnvironmentVariable($name, 'Process')
    if ($value -and $value.Length -ge 8 -and $value -notmatch '^(replace|example|your|test|change|<|contractmind$|localhost$|qwen-plus$)') { $secretValues.Add($value) }
}

function Get-ScannableFiles([string]$Base) {
    Get-ChildItem -LiteralPath $Base -Recurse -File -Force | Where-Object {
        $file = $_
        $relative = $file.FullName.Substring($Base.Length).TrimStart('\')
        $segments = $relative -split '[\\/]'
        if ($segments | Where-Object { $excludedDirectoryNames -contains $_ }) { return $false }
        foreach ($pattern in $excludedFilePatterns) { if ($file.Name -like $pattern -and $file.Name -ne '.env.example') { return $false } }
        return $textExtensions -contains $file.Extension.ToLowerInvariant()
    }
}

function Assert-NoSensitiveContent([string]$Base, [string]$Label) {
    $findings = [System.Collections.Generic.List[string]]::new()
    foreach ($file in Get-ScannableFiles -Base $Base) {
        $content = [System.IO.File]::ReadAllText($file.FullName)
        $relative = $file.FullName.Substring($Base.Length).TrimStart('\')
        foreach ($secret in $secretValues) { if ($content.Contains($secret)) { $findings.Add("$relative contains a value from real .env") } }
        if ($content -match '(?i)Bearer\s+eyJ[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{10,}') { $findings.Add("$relative contains a Bearer JWT") }
        if ($content -match '(?i)(sk|dashscope)[-_][A-Za-z0-9]{20,}') { $findings.Add("$relative contains an API-key-like token") }
        foreach ($match in [regex]::Matches($content, '(?m)^\s*QWEN_API_KEY\s*=\s*([^\r\n]*)$')) {
            $assigned = $match.Groups[1].Value.Trim().Trim('"').Trim("'")
            if ($assigned.Length -ge 8 -and $assigned -notmatch '^(replace|example|your|test|change|<)') { $findings.Add("$relative contains a non-placeholder QWEN_API_KEY assignment") }
        }
        if ($content -match '(?<!\d)1[3-9]\d{9}(?!\d)') { $findings.Add("$relative contains a mainland mobile-number pattern") }
        if ($content -match '(?<!\d)\d{17}[0-9Xx](?!\d)') { $findings.Add("$relative contains an identity-number pattern") }
        if ($content -match '(?i)C:\\Users\\') { $findings.Add("$relative contains an absolute C:\Users path") }
        foreach ($match in [regex]::Matches($content, '(?i)[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}')) {
            if ($match.Value -notmatch '(example\.(com|org|test)|localhost)$') { $findings.Add("$relative contains an email address") }
        }
    }
    if ($findings.Count -gt 0) { throw "$Label sensitive scan failed:`n$($findings | Sort-Object -Unique | Out-String)" }
    $checks.Add("$Label sensitive scan: PASSED")
}

Assert-NoSensitiveContent -Base $root -Label 'Source tree'
[System.IO.Directory]::CreateDirectory($package) | Out-Null
$copyDirectories = @('backend','frontend','ai-service','docker','docs','evaluation','scripts')
foreach ($directory in $copyDirectories) {
    $source = Join-Path $root $directory
    if (-not (Test-Path -LiteralPath $source)) { continue }
    $destination = Join-Path $package $directory
    $arguments = @($source,$destination,'/E','/NFL','/NDL','/NJH','/NJS','/NP','/R:1','/W:1','/XD') + $excludedDirectoryNames + @('/XF') + $excludedFilePatterns
    & robocopy @arguments | Out-Null
    if ($LASTEXITCODE -gt 7) { throw "robocopy failed for $directory with exit code $LASTEXITCODE" }
}
foreach ($file in 'docker-compose.yml','.env.example','README.md') {
    Copy-Item -LiteralPath (Join-Path $root $file) -Destination $package -Force
}
Assert-NoSensitiveContent -Base $package -Label 'Copied package'

$reportPath = Join-Path $package 'BUILD-REPORT.md'
$duration = [Math]::Round(((Get-Date) - $started).TotalSeconds, 1)
$report = @(
    '# ContractMind 比赛包构建报告',
    '',
    "- 构建时间：$((Get-Date).ToString('yyyy-MM-dd HH:mm:ss zzz'))",
    "- 构建耗时：$duration 秒",
    '- 指标状态：NOT_EVALUATED（未执行最终真实指标评测）',
    '- 模型路线：QwenApiProvider / qwen-plus；未进行参数微调',
    '',
    '## 自动检查',
    ''
) + ($checks | ForEach-Object { "- $_" }) + @(
    '',
    '## 排除项',
    '',
    '- 未包含真实 `.env`、密钥、JWT、真实合同、评测原始数据、构建缓存、依赖缓存、Docker 数据或命名卷。',
    '- `.env.example` 仅包含占位符。'
)
$report | Set-Content -LiteralPath $reportPath -Encoding utf8

$manifestPath = Join-Path $package 'SHA256SUMS.txt'
$hashLines = Get-ChildItem -LiteralPath $package -Recurse -File | Where-Object { $_.FullName -ne $manifestPath } | Sort-Object FullName | ForEach-Object {
    $relative = $_.FullName.Substring($package.Length + 1).Replace('\','/')
    $hash = (Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
    "$hash  $relative"
}
$hashLines | Set-Content -LiteralPath $manifestPath -Encoding ascii
Assert-NoSensitiveContent -Base $package -Label 'Final package'
Compress-Archive -Path (Join-Path $package '*') -DestinationPath $zip -CompressionLevel Optimal

$files = @(Get-ChildItem -LiteralPath $package -Recurse -File)
$bytes = ($files | Measure-Object Length -Sum).Sum
Write-Host "Competition package created: $package"
Write-Host "ZIP created: $zip"
Write-Host "Files=$($files.Count), Bytes=$bytes"
Write-Host "SHA-256 manifest: $manifestPath"

