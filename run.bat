@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title PEWS - Launcher

if not exist ".venv\Scripts\python.exe" (
  echo [ERROR] Not installed yet. Double-click install.bat first.
  pause
  exit /b 1
)
if not exist "frontend\node_modules\vite" (
  echo [ERROR] Frontend packages missing. Double-click install.bat first.
  pause
  exit /b 1
)
if not exist ".env" copy /y ".env.example" ".env" >nul

rem ---- refuse to start twice ------------------------------------------------------
powershell -NoProfile -Command "if (Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue) { exit 1 }" >nul 2>nul
if errorlevel 1 (
  echo [ERROR] Port 8000 is already in use ^(is PEWS already running?^). Run stop.bat first.
  pause
  exit /b 1
)
powershell -NoProfile -Command "if (Get-NetTCPConnection -LocalPort 5173 -State Listen -ErrorAction SilentlyContinue) { exit 1 }" >nul 2>nul
if errorlevel 1 (
  echo [ERROR] Port 5173 is already in use ^(is PEWS already running?^). Run stop.bat first.
  pause
  exit /b 1
)

echo Starting backend  : http://127.0.0.1:8000   (API docs: http://127.0.0.1:8000/docs)
start "PEWS Backend" cmd /k ".venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload --reload-dir backend --reload-dir ml"

echo Starting frontend : http://localhost:5173
start "PEWS Frontend" /D "%~dp0frontend" cmd /k "npm run dev -- --host localhost --port 5173 --strictPort"

echo Waiting for the backend to become ready (first start loads data and trains the models)...
set /a tries=0
:wait
set /a tries+=1
powershell -NoProfile -Command "try { $r = Invoke-WebRequest -UseBasicParsing -Uri http://127.0.0.1:8000/api/health -TimeoutSec 3; if ($r.StatusCode -eq 200) { exit 0 } else { exit 1 } } catch { exit 1 }" >nul 2>nul
if not errorlevel 1 goto :ready
if %tries% GEQ 60 goto :timeout
timeout /t 2 /nobreak >nul
goto :wait

:ready
echo [ok] Backend is ready.
timeout /t 2 /nobreak >nul
start "" "http://localhost:5173"
echo.
echo PEWS is running. Browser opened at http://localhost:5173
echo To stop everything, double-click stop.bat.
timeout /t 5 >nul
endlocal & exit /b 0

:timeout
echo [WARN] The backend did not answer within 2 minutes. Look at the "PEWS Backend" window for errors.
pause
endlocal & exit /b 1
