@echo off
setlocal
cd /d "%~dp0"
echo ELMS BTC HYPOTHETICAL TRADE REVIEW - local read only, no Coinbase orders
echo This does NOT stop or modify your existing research monitor.
echo.
if not exist ".venv\Scripts\python.exe" (
  echo Local Python environment was not found.
  echo.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" run_paper_trade_review.py --last 5
set "EXIT_CODE=%ERRORLEVEL%"
echo.
if not "%EXIT_CODE%"=="0" (
  echo TRADE REVIEW UNAVAILABLE. No paper data modified.
) else (
  echo TRADE REVIEW COMPLETE. No trades sent or modified.
)
echo.
pause
exit /b %EXIT_CODE%
