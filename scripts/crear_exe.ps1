# Gandeiro - O Relevo: genera dist\Gandeiro.exe (un solo archivo, sin consola)
# Uso: doble clic en crear_exe.bat
# Nota: archivo en ASCII puro a proposito (PowerShell 5.1 lee los .ps1 sin BOM como ANSI).
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)

uv sync
if ($LASTEXITCODE -ne 0) { throw "Ha fallado 'uv sync'. Ejecuta antes instalar.bat" }

uv run --with pyinstaller pyinstaller --noconfirm --clean --onefile --windowed --name Gandeiro --icon scripts\gandeiro.ico --paths src --add-data "src\gandeiro\datos;gandeiro\datos" scripts\lanzador.py
if ($LASTEXITCODE -ne 0) { throw "Ha fallado PyInstaller." }

Write-Host ""
Write-Host "Listo: dist\Gandeiro.exe (se puede copiar a cualquier PC con Windows 10/11)" -ForegroundColor Green
