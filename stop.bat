@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title PEWS - Stop
echo Stopping PEWS servers...
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\stop_servers.ps1"
if errorlevel 1 (
  echo [WARN] A process is still listening on port 8000 or 5173. Close its window manually.
) else (
  echo [ok] Backend and frontend stopped. Ports 8000 and 5173 are free.
)
timeout /t 3 >nul
endlocal & exit /b 0
