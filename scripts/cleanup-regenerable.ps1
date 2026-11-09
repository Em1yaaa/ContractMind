[CmdletBinding()]
param(
    [switch]$Apply
)

$ErrorActionPreference = "Stop"
$projectRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot "..")).Path.TrimEnd("\")
$projectPrefix = $projectRoot + "\"
$protectedContractExtensions = @(
    ".pdf", ".doc", ".docx", ".rtf", ".odt", ".wps", ".txt",
    ".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp"
)

function Assert-ProjectPath {
    param([Parameter(Mandatory = $true)][string]$Path)

    $resolved = (Resolve-Path -LiteralPath $Path).Path
    if (-not $resolved.StartsWith($projectPrefix, [System.StringComparison]::OrdinalIgnoreCase)) {
        throw "Refusing to clean a path outside the project: $resolved"
    }
    return $resolved
}

function Get-TreeBytes {
    param([Parameter(Mandatory = $true)][string]$Path)

    if (-not (Test-Path -LiteralPath $Path)) {
        return [int64]0
    }

    $item = Get-Item -LiteralPath $Path -Force
    if (-not $item.PSIsContainer) {
        return [int64]$item.Length
    }

    $measurement = Get-ChildItem -LiteralPath $Path -Force -Recurse -File -ErrorAction SilentlyContinue |
        Measure-Object -Property Length -Sum
    return [int64]$measurement.Sum
}

function Remove-RegenerableDirectory {
    param(
        [Parameter(Mandatory = $true)][string]$Path,
        [Parameter(Mandatory = $true)][string]$Category
    )

    if (-not (Test-Path -LiteralPath $Path)) {
        return
    }

    $safePath = Assert-ProjectPath -Path $Path
    $protectedFiles = @(
        Get-ChildItem -LiteralPath $safePath -Force -Recurse -File -ErrorAction SilentlyContinue |
            Where-Object { $protectedContractExtensions -contains $_.Extension.ToLowerInvariant() }
    )
    if ($protectedFiles.Count -gt 0) {
        Write-Warning ("Skipped {0}: found {1} protected contract/document file(s)." -f $safePath, $protectedFiles.Count)
        return
    }
    $bytes = Get-TreeBytes -Path $safePath
    if ($Apply) {
        Remove-Item -LiteralPath $safePath -Force -Recurse
    }
    $script:results.Add([pscustomobject]@{
        Category = $Category
        Path = $safePath
        Bytes = $bytes
    })
}

$results = [System.Collections.Generic.List[object]]::new()

# Only generated validation/runtime artifacts are listed here. Contract files,
# uploaded storage, OCR pages, reports, databases, dependencies, and deployment
# packages are intentionally excluded.
$generatedDirectories = @(
    @{ Path = "storage\temp\mysql-validation"; Category = "temporary MySQL validation data" },
    @{ Path = "tmp"; Category = "document/UI rendering workspace" },
    @{ Path = "ui-prototype\node_modules\.vite"; Category = "inactive Vite cache" },
    @{ Path = "backend\.pytest_cache"; Category = "pytest cache" },
    @{ Path = "backend\.ruff_cache"; Category = "Ruff cache" },
    @{ Path = ".ruff_cache"; Category = "Ruff cache" },
    @{ Path = "frontend\test-results"; Category = "empty test result marker" },
    @{ Path = "ui-prototype\test-results"; Category = "empty test result marker" }
)

foreach ($entry in $generatedDirectories) {
    Remove-RegenerableDirectory -Path (Join-Path $projectRoot $entry.Path) -Category $entry.Category
}

$pycacheDirectories = @(
    Get-ChildItem -LiteralPath $projectRoot -Force -Recurse -Directory -Filter "__pycache__" -ErrorAction SilentlyContinue |
        Sort-Object { $_.FullName.Length } -Descending
)
$pycacheBytes = [int64]0
$pycacheCount = 0
foreach ($directory in $pycacheDirectories) {
    if (-not (Test-Path -LiteralPath $directory.FullName)) {
        continue
    }
    $safePath = Assert-ProjectPath -Path $directory.FullName
    $pycacheBytes += Get-TreeBytes -Path $safePath
    if ($Apply) {
        Remove-Item -LiteralPath $safePath -Force -Recurse
    }
    $pycacheCount++
}
$results.Add([pscustomobject]@{
    Category = "Python bytecode cache"
    Path = "$pycacheCount __pycache__ directories"
    Bytes = $pycacheBytes
})

# Package source maps are developer navigation aids. They are not loaded by the
# application or used by the production build. Preserve the active frontend
# Vite cache so a running local development server is not disturbed.
$nodeModuleRoots = @(
    (Join-Path $projectRoot "frontend\node_modules"),
    (Join-Path $projectRoot "ui-prototype\node_modules")
)
$activeViteCachePrefix = (Join-Path $projectRoot "frontend\node_modules\.vite") + "\"
$sourceMapBytes = [int64]0
$sourceMapCount = 0
foreach ($nodeModuleRoot in $nodeModuleRoots) {
    if (-not (Test-Path -LiteralPath $nodeModuleRoot)) {
        continue
    }
    $safeNodeModuleRoot = Assert-ProjectPath -Path $nodeModuleRoot
    $sourceMaps = @(
        Get-ChildItem -LiteralPath $safeNodeModuleRoot -Force -Recurse -File -Filter "*.map" -ErrorAction SilentlyContinue
    )
    foreach ($sourceMap in $sourceMaps) {
        if ($sourceMap.FullName.StartsWith($activeViteCachePrefix, [System.StringComparison]::OrdinalIgnoreCase)) {
            continue
        }
        $safePath = Assert-ProjectPath -Path $sourceMap.FullName
        $sourceMapBytes += $sourceMap.Length
        if ($Apply) {
            Remove-Item -LiteralPath $safePath -Force
        }
        $sourceMapCount++
    }
}
$results.Add([pscustomobject]@{
    Category = "dependency source maps"
    Path = "$sourceMapCount .map files; active frontend Vite cache preserved"
    Bytes = $sourceMapBytes
})

$totalBytes = [int64](($results | Measure-Object -Property Bytes -Sum).Sum)
$results |
    Select-Object Category, Path, @{ Name = "MiB"; Expression = { [math]::Round($_.Bytes / 1MB, 2) } } |
    Format-Table -AutoSize

$mode = if ($Apply) { "removed" } else { "would remove" }
Write-Host ("Total {0}: {1:N2} MiB ({2} bytes)" -f $mode, ($totalBytes / 1MB), $totalBytes)
if (-not $Apply) {
    Write-Host "Dry run only. Re-run with -Apply to perform the cleanup."
}
