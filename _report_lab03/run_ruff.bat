@echo off
cd /d "%~dp0.."
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0run_ruff.ps1"
echo.
echo Done. You can close this window.
pause
