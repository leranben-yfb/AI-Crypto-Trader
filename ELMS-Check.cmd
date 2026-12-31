@echo off
setlocal
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\validate_research.ps1" %*
set "RESULT=%ERRORLEVEL%"
echo.
if not "%RESULT%"=="0" (
  echo ELMS CHECK HALTED. Review runtime\validation_latest.txt
) else (
  echo ELMS CHECK COMPLETE. Review runtime\validation_latest.txt
)
echo.
pause
exit /b %RESULT%
