$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

Write-Host "== AshkanERP Phase 121 Release Build ==" -ForegroundColor Cyan
python -m pip install -r requirements.txt
python -m pip install pyinstaller

if (Test-Path build) { Remove-Item build -Recurse -Force }
if (Test-Path dist) { Remove-Item dist -Recurse -Force }
if (Test-Path release) { Remove-Item release -Recurse -Force }
New-Item -ItemType Directory -Force release | Out-Null

python -m PyInstaller --clean --noconfirm packaging/AshkanERP.spec

Write-Host "Portable build created at dist\AshkanERP" -ForegroundColor Green
Write-Host "To build the Windows installer, install Inno Setup 6 and run:" -ForegroundColor Yellow
Write-Host "  ISCC.exe packaging\AshkanERP.iss" -ForegroundColor Yellow
