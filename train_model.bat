@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title PEWS - Train models
if not exist ".venv\Scripts\python.exe" (
  echo [ERROR] Not installed yet. Double-click install.bat first.
  pause
  exit /b 1
)
echo Training Random Forest (risk) and Isolation Forest (anomaly) models...
echo NOTE: with the bundled sample the results describe SIMULATED data, not real-world accuracy.
".venv\Scripts\python.exe" -m ml.training.train_model %*
if errorlevel 1 (
  echo [ERROR] Training failed. See the messages above.
  pause
  exit /b 1
)
echo.
echo [ok] Models saved to ml\saved_models\  ^(restart run.bat to use them, or press "Re-train" in the UI^)
pause
endlocal & exit /b 0
