@echo off
setlocal
cd /d "%~dp0"
echo ELMS BTC RESEARCH STATUS - local read only, no Coinbase orders
echo This does NOT stop or interrupt the existing research monitor.
echo.
if not exist ".venv\Scripts\python.exe" (
  echo Local .venv Python was not found. Run ELMS-Check.cmd when monitor is stopped.
  echo.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" run_operator_status.py
set "EXIT_CODE=%ERRORLEVEL%"
echo.
if not "%EXIT_CODE%"=="0" (
  echo STATUS INSPECTION FAILED. No paper data modified.
) else (
  echo STATUS INSPECTION COMPLETE. Monitor unchanged.
)
echo.
pause
exit /b %EXIT_CODE%
