@echo off
cd /d "%~dp0"
where uv >nul 2>nul
if errorlevel 1 (
    echo uv was not found. Install uv from https://docs.astral.sh/uv/getting-started/installation/
    pause
    exit /b 1
)
echo Installing the browser component (one time, a few minutes)...
uv sync
if errorlevel 1 (
    echo Dependency setup failed.
    pause
    exit /b 1
)
uv run playwright install chromium
if errorlevel 1 (
    echo Chromium installation failed.
    pause
    exit /b 1
)
echo.
echo Done. Now double-click run.bat
pause
