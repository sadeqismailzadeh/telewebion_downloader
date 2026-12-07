@echo off
cd /d "%~dp0"
where uv >nul 2>nul
if errorlevel 1 (
    echo uv was not found. Install uv from https://docs.astral.sh/uv/getting-started/installation/
    pause
    exit /b 1
)
uv run telewebion_idm.py
if errorlevel 1 pause
