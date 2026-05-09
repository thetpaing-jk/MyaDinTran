param(
    [string]$Version = "0.1.0",
    [string]$TesseractRoot = "C:\Program Files\Tesseract-OCR",
    [switch]$SkipAppBuild
)

$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $projectRoot

if (-not $SkipAppBuild) {
    & (Join-Path $PSScriptRoot "Build-MyaDinTran.ps1") -TesseractRoot $TesseractRoot
}

$iscc = (Get-Command "ISCC.exe" -ErrorAction SilentlyContinue).Source
if (-not $iscc) {
    $candidates = @(
        (Join-Path $env:LOCALAPPDATA "Programs\Inno Setup 6\ISCC.exe"),
        "C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
        "C:\Program Files\Inno Setup 6\ISCC.exe"
    )
    foreach ($candidate in $candidates) {
        if (Test-Path $candidate) {
            $iscc = $candidate
            break
        }
    }
}

if (-not $iscc) {
    throw "Inno Setup compiler was not found. Install it once on the build machine with: winget install --id JRSoftware.InnoSetup -e"
}

New-Item -ItemType Directory -Force -Path "installer-output" | Out-Null
& $iscc "/DMyAppVersion=$Version" "installer\MyaDinTran.iss"
