@echo off
setlocal
cd /d "%~dp0"
echo ELMS PUBLIC BTC FUTURES STREAM STATUS - LOCAL READ ONLY
echo This does not stop the existing market monitor or order-flow window.
echo.
if not exist ".venv\Scripts\python.exe" (
  echo Python virtual environment missing.
  goto done
)
".venv\Scripts\python.exe" run_orderflow_status.py
:done
echo.
pause
endlocal
