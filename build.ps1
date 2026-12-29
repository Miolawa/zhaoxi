# Build script for "ZhaoXi" - Windows desktop app (ASCII only for Windows PowerShell 5.1 compatibility).
# Produces: dist\朝夕\朝夕.exe, release\朝夕-v1.0.0-win64.zip and the Inno Setup installer.
# Usage:  .\build.ps1   (or: powershell -ExecutionPolicy Bypass -File .\build.ps1)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot

$env:PYTHONIOENCODING = 'utf-8'
$python = (Get-Command python).Source
$name = [string][char]0x671D + [char]0x5915   # ZhaoXi
$icon = 'frontend\static\assets\icon.ico'
$version = '1.0.0'
$releaseDir = Join-Path $PSScriptRoot 'release'
New-Item -ItemType Directory -Force -Path $releaseDir | Out-Null

if (-not (Test-Path -LiteralPath $icon)) {
    throw "Missing application icon: $icon"
}

Write-Host '[1/4] Checking PyInstaller...'
& $python -m PyInstaller --version | Out-Null
if ($LASTEXITCODE -ne 0) {
    throw 'PyInstaller is missing. Run: python -m pip install -r requirements-dev.txt'
}

Write-Host '[2/4] Building portable onedir bundle...'
& $python -m PyInstaller --noconfirm --clean --windowed --onedir `
    --name $name `
    --icon $icon `
    --add-data "frontend;frontend" `
    --add-data "vendor\lunardate.py;vendor" `
    --hidden-import "webview.platforms.winforms" `
    --hidden-import "webview.platforms.edgechromium" `
    --hidden-import "clr" `
    --hidden-import "clr_loader" `
    --hidden-import "pystray" `
    --hidden-import "pystray._win32" `
    --exclude-module "tkinter" `
    app.py
if ($LASTEXITCODE -ne 0) {
    throw 'PyInstaller build failed'
}

$distDir = Join-Path $PSScriptRoot ("dist\" + $name)
$exe = Join-Path $distDir ($name + '.exe')
if (-not (Test-Path -LiteralPath $exe)) {
    throw "Build output not found: $exe"
}

Write-Host '[3/4] Packing portable zip...'
$zipPath = Join-Path $releaseDir ($name + '-v' + $version + '-win64.zip')
if (Test-Path -LiteralPath $zipPath) {
    Remove-Item -LiteralPath $zipPath -Force
}
Compress-Archive -Path $distDir -DestinationPath $zipPath -CompressionLevel Optimal -Force
if (-not (Test-Path -LiteralPath $zipPath)) { throw 'Portable zip was not created' }

Write-Host '[4/4] Compiling the installer (Inno Setup)...'
$iscc = Join-Path $PSScriptRoot '.build-tools\InnoSetup\ISCC.exe'
if (Test-Path -LiteralPath $iscc) {
    & $iscc (Join-Path $PSScriptRoot 'installer.iss')
    if ($LASTEXITCODE -ne 0) { throw 'Inno Setup build failed' }
    Write-Host ('Done. Installer + portable zip are in: ' + $releaseDir)
} else {
    Write-Warning 'ISCC.exe not found in .build-tools\InnoSetup; skipped installer compilation.'
    Write-Host ('Done. Portable zip: ' + $zipPath)
}
