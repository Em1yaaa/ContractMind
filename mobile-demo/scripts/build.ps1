param([switch]$Offline, [string]$SdkRoot = '', [string]$JdkRoot = '')
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$mobileRoot = Split-Path -Parent $PSScriptRoot
if (-not $SdkRoot) { $SdkRoot = $env:ANDROID_HOME }
if (-not $SdkRoot) { $SdkRoot = $env:ANDROID_SDK_ROOT }
if (-not $SdkRoot) { $SdkRoot = Join-Path $env:LOCALAPPDATA 'Android\Sdk' }
if (-not (Test-Path -LiteralPath (Join-Path $SdkRoot 'platforms\android-35\android.jar'))) {
    throw 'Android SDK platform 35 is required. Set ANDROID_HOME or pass -SdkRoot.'
}
if (-not $JdkRoot) { $JdkRoot = $env:JAVA_HOME }
if ($JdkRoot) { $env:JAVA_HOME = $JdkRoot }
$javaExecutable = if ($JdkRoot) { Join-Path $JdkRoot 'bin\java.exe' } else { 'java.exe' }
& $javaExecutable -version
if ($LASTEXITCODE -ne 0) { throw 'JDK 17 or compatible JDK is required.' }
$sdkLine = 'sdk.dir=' + ([IO.Path]::GetFullPath($SdkRoot).Replace('\','/'))
[IO.File]::WriteAllText((Join-Path $mobileRoot 'local.properties'), $sdkLine + [Environment]::NewLine, (New-Object Text.UTF8Encoding($false)))
Push-Location $mobileRoot
try {
    $buildArgs = @('assembleRelease', '--console=plain')
    if ($Offline) { $buildArgs += '--offline' }
    & (Join-Path $mobileRoot 'gradlew.bat') @buildArgs
    if ($LASTEXITCODE -ne 0) { throw 'APK build failed.' }
    $builtApk = Join-Path $mobileRoot 'app\build\outputs\apk\release\app-release.apk'
    & (Join-Path $SdkRoot 'build-tools\35.0.0\apksigner.bat') verify --verbose $builtApk
    if ($LASTEXITCODE -ne 0) { throw 'APK signature verification failed.' }
    $distRoot = Join-Path $mobileRoot 'dist'
    New-Item -ItemType Directory -Force -Path $distRoot | Out-Null
    $targetApk = Join-Path $distRoot 'ContractMind-Mobile-1.3.apk'
    Copy-Item -LiteralPath $builtApk -Destination $targetApk -Force
    $digest = (Get-FileHash -Algorithm SHA256 -LiteralPath $targetApk).Hash.ToLowerInvariant()
    [IO.File]::WriteAllText((Join-Path $distRoot 'SHA256SUMS.txt'), $digest + '  ContractMind-Mobile-1.3.apk' + [Environment]::NewLine, (New-Object Text.UTF8Encoding($false)))
    Write-Host "APK ready: $targetApk"
} finally { Pop-Location }
