@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title PEWS - Install
echo ==========================================================
echo  AI-Based Pandemic Early Warning System - Installation
echo ==========================================================

rem ---- 1. Python (3.10+) ---------------------------------------------------
set "PY="
python -c "import sys; sys.exit(0 if sys.version_info[:2] >= (3,10) else 1)" >nul 2>nul && set "PY=python"
if not defined PY (
  py -3 -c "import sys; sys.exit(0 if sys.version_info[:2] >= (3,10) else 1)" >nul 2>nul && set "PY=py -3"
)
if not defined PY (
  echo [ERROR] Python 3.10 or newer was not found.
  echo         Install it from https://www.python.org/downloads/ and tick "Add python.exe to PATH".
  echo         ^(The Microsoft Store "python" shortcut does not count.^)
  goto :fail
)
for /f "delims=" %%v in ('%PY% -c "import sys; print(sys.version.split()[0])"') do echo [ok] Python %%v

rem ---- 2. Node.js / npm ------------------------------------------------------
where node >nul 2>nul
if errorlevel 1 (
  echo [ERROR] Node.js was not found. Install Node.js 18 or newer from https://nodejs.org/
  goto :fail
)
where npm >nul 2>nul
if errorlevel 1 (
  echo [ERROR] npm was not found. Re-install Node.js from https://nodejs.org/
  goto :fail
)
node -e "process.exit(Number(process.versions.node.split('.')[0]) >= 18 ? 0 : 1)" >nul 2>nul
if errorlevel 1 (
  echo [ERROR] Node.js 18 or newer is required.
  goto :fail
)
for /f "delims=" %%v in ('node --version') do echo [ok] Node.js %%v

rem ---- 3. Virtual environment + Python packages ---------------------------------
if not exist ".venv\Scripts\python.exe" (
  echo [1/5] Creating Python virtual environment...
  %PY% -m venv .venv
  if errorlevel 1 goto :fail
) else (
  echo [1/5] Virtual environment already exists - reusing it.
)
echo [2/5] Installing Python dependencies (this can take a few minutes)...
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check --upgrade pip
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r backend\requirements-dev.txt
if errorlevel 1 (
  echo [ERROR] Python dependency installation failed. Check your internet connection and the messages above.
  goto :fail
)

rem ---- 4. Frontend packages ------------------------------------------------------
echo [3/5] Installing frontend dependencies...
pushd frontend
call npm install --no-audit --no-fund
if errorlevel 1 (
  popd
  echo [ERROR] npm install failed. Check your internet connection and the messages above.
  goto :fail
)
popd

rem ---- 5. Environment file + database ---------------------------------------------
echo [4/5] Preparing environment file...
if not exist ".env" (
  copy /y ".env.example" ".env" >nul
  echo [ok] Created .env from .env.example
) else (
  echo [ok] .env already exists - kept unchanged.
)

echo [5/5] Initialising the database (existing data is never overwritten)...
".venv\Scripts\python.exe" -m backend.app.init_db
if errorlevel 1 (
  echo [ERROR] Database initialisation failed. See the messages above.
  goto :fail
)

rem ---- Verify -----------------------------------------------------------------------
echo Verifying essential packages...
".venv\Scripts\python.exe" -c "import fastapi, uvicorn, sqlalchemy, pydantic, pandas, numpy, sklearn, joblib, multipart, pytest; print('[ok] Python packages import correctly')"
if errorlevel 1 (
  echo [ERROR] A required Python package could not be imported.
  goto :fail
)
if not exist "frontend\node_modules\vite" (
  echo [ERROR] Frontend packages are missing after npm install.
  goto :fail
)
echo [ok] Frontend packages present

echo.
echo ==========================================================
echo  INSTALLATION SUCCESSFUL
echo  Next: double-click run.bat, then open http://localhost:5173
echo ==========================================================
pause
endlocal & exit /b 0

:fail
echo.
echo ==========================================================
echo  INSTALLATION FAILED - see the message above.
echo ==========================================================
pause
endlocal & exit /b 1
