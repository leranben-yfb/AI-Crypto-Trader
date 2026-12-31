@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Missing local Python environment at .venv\Scripts\python.exe
  goto done
)
if not exist "%USERPROFILE%\Desktop\CBONE\cdp_api_key.json" (
  echo Missing existing READ-ONLY Coinbase key at Desktop\CBONE\cdp_api_key.json
  goto done
)
echo.
echo ELMS BTC RESEARCH MONITOR - no live Coinbase orders
echo Paper account and funding journal will be updated locally.
echo Keep this window OPEN; press Ctrl+C to stop.
echo Do NOT run other paper/funding monitors simultaneously.
echo.
".venv\Scripts\python.exe" run_research_session.py --key-file "%USERPROFILE%\Desktop\CBONE\cdp_api_key.json" --interval-seconds 300 --days 2 --equity 10000
echo.
echo Monitor ended. No live trading was enabled.
:done
echo.
pause
endlocal
