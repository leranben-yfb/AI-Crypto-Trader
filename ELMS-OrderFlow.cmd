@echo off
setlocal
cd /d "%~dp0"
echo ELMS REAL-TIME FUTURES MARKET DEPTH / ORDER FLOW RESEARCH
echo PUBLIC Coinbase WebSocket ONLY - NO KEYS, NO ORDERS, NO LIVE TRADES.
echo Run this alongside ELMS-Monitor.cmd in a SECOND foreground window.
echo Futures contract: BIP-20DEC30-CDE
echo A socket connection alone does NOT prove the futures depth is supported.
echo Unverified product or stale depth = NO TRUSTED MARKET SIGNAL.
echo Keep this window OPEN. Ctrl+C to stop.
echo.
if not exist ".venv\Scripts\python.exe" (
  echo Python virtual environment not present.
  goto done
)
".venv\Scripts\python.exe" -c "import websocket" >nul 2>&1
if errorlevel 1 (
  echo Installing public WebSocket dependency in existing Python venv.
  ".venv\Scripts\python.exe" -m pip install "websocket-client>=1.8,<2"
  if errorlevel 1 (
    echo WebSocket dependency installation failed. Existing ELMS-Monitor.cmd is unaffected.
    goto done
  )
)
".venv\Scripts\python.exe" run_live_futures_flow.py
echo.
echo Futures market-depth research process ended.
:done
echo.
pause
endlocal
