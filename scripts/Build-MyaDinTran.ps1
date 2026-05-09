param(
    [string]$TesseractRoot = "C:\Program Files\Tesseract-OCR",
    [switch]$NoTesseractBundle
)

$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $PSScriptRoot
$bundleRoot = Join-Path $projectRoot "build-vendor\tesseract"
$iconPath = Join-Path $projectRoot "src\myadintran\assets\myadintran.ico"

Set-Location $projectRoot

$pyinstallerArgs = @(
    "-m", "PyInstaller",
    "--noconfirm",
    "--clean",
    "--windowed",
    "--icon", $iconPath,
    "--name", "MyaDinTran",
    "--paths", "src",
    "--add-data", "src\myadintran\assets\myadintran.ico;myadintran\assets",
    "--collect-all", "google.genai",
    "--collect-all", "openai",
    "--collect-all", "dxcam",
    "--hidden-import", "keyboard",
    "--hidden-import", "pytesseract"
)

if (-not $NoTesseractBundle) {
    $tesseractExe = Join-Path $TesseractRoot "tesseract.exe"
    $engData = Join-Path $TesseractRoot "tessdata\eng.traineddata"

    if (-not (Test-Path $tesseractExe)) {
        throw "Tesseract executable not found at $tesseractExe"
    }
    if (-not (Test-Path $engData)) {
        throw "English tessdata not found at $engData"
    }

    if (Test-Path $bundleRoot) {
        Remove-Item $bundleRoot -Recurse -Force
    }
    New-Item -ItemType Directory -Force -Path $bundleRoot | Out-Null
    New-Item -ItemType Directory -Force -Path (Join-Path $bundleRoot "tessdata") | Out-Null

    Copy-Item $tesseractExe $bundleRoot
    Copy-Item (Join-Path $TesseractRoot "*.dll") $bundleRoot
    Copy-Item $engData (Join-Path $bundleRoot "tessdata")

    $osdData = Join-Path $TesseractRoot "tessdata\osd.traineddata"
    if (Test-Path $osdData) {
        Copy-Item $osdData (Join-Path $bundleRoot "tessdata")
    }

    $pyinstallerArgs += @("--add-data", "$bundleRoot;tesseract")
}

$pyinstallerArgs += @("src\myadintran\__main__.py")

python @pyinstallerArgs

Copy-Item ".env.example" "dist\MyaDinTran\.env.example" -Force
