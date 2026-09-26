# Gandeiro - O Relevo: instalacion en Windows 10/11
# Uso: doble clic en instalar.bat
#   o: powershell -ExecutionPolicy Bypass -File scripts\instalar.ps1
# Nota: archivo en ASCII puro a proposito (PowerShell 5.1 lee los .ps1 sin BOM como ANSI).
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)

function Test-Uv {
    return [bool](Get-Command uv -ErrorAction SilentlyContinue)
}

Write-Host ""
Write-Host "== Gandeiro: instalando el entorno ==" -ForegroundColor Yellow

if (-not (Test-Uv)) {
    Write-Host "No se encuentra uv. Instalandolo..." -ForegroundColor Cyan
    $hayWinget = [bool](Get-Command winget -ErrorAction SilentlyContinue)
    $ok = $false
    if ($hayWinget) {
        winget install --id astral-sh.uv -e --silent --accept-source-agreements --accept-package-agreements
        $ok = ($LASTEXITCODE -eq 0)
    }
    if (-not $ok) {
        Invoke-RestMethod "https://astral.sh/uv/install.ps1" | Invoke-Expression
    }
    # Refrescar el PATH de esta sesion sin cerrar la consola
    $rutaUsuario = [Environment]::GetEnvironmentVariable("Path", "User")
    $rutaMaquina = [Environment]::GetEnvironmentVariable("Path", "Machine")
    $env:Path = "$env:USERPROFILE\.local\bin;$rutaUsuario;$rutaMaquina"
    if (-not (Test-Uv)) {
        throw "uv esta instalado pero no aparece en el PATH. Cierra la ventana y vuelve a ejecutar instalar.bat"
    }
}
uv --version

Write-Host ""
Write-Host "Preparando Python 3.12 y las dependencias (pygame-ce, pytest)..." -ForegroundColor Cyan
uv sync
if ($LASTEXITCODE -ne 0) { throw "Ha fallado 'uv sync'." }

Write-Host ""
Write-Host "Comprobando el motor de simulacion..." -ForegroundColor Cyan
uv run pytest -q
if ($LASTEXITCODE -ne 0) { throw "Hay tests que fallan." }

Write-Host ""
Write-Host "Instalacion completa. Para jugar: doble clic en jugar.bat" -ForegroundColor Green
