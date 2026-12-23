@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title PEWS - Tests
if not exist ".venv\Scripts\python.exe" (
  echo [ERROR] Not installed yet. Double-click install.bat first.
  pause
  exit /b 1
)
set "FAILED=0"

echo ===== 1/3 Backend + ML tests (pytest) =====
".venv\Scripts\python.exe" -m pytest tests -v
if errorlevel 1 set "FAILED=1"

echo.
echo ===== 2/3 Frontend unit tests (Vitest) =====
pushd frontend
call npm test
if errorlevel 1 set "FAILED=1"

echo.
echo ===== 3/3 Frontend production build =====
call npm run build
if errorlevel 1 set "FAILED=1"
popd

echo.
if "%FAILED%"=="0" (
  echo ALL CHECKS PASSED
) else (
  echo SOME CHECKS FAILED - see the output above.
)
pause
endlocal & exit /b %FAILED%
