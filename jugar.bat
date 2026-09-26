@echo off
chcp 65001 >nul
cd /d "%~dp0"
if exist ".venv\Scripts\gandeiro-gui.exe" (
    start "" ".venv\Scripts\gandeiro-gui.exe"
    exit /b 0
)
where uv >nul 2>nul
if errorlevel 1 (
    echo Primero ejecuta instalar.bat
    pause
    exit /b 1
)
uv run gandeiro
if errorlevel 1 pause
