@echo off
REM Stops Review Texts if it is running in the other window.
echo Stopping Review Texts...
taskkill /FI "WINDOWTITLE eq ReviewTexting*" /T /F >nul 2>nul
if errorlevel 1 (
  echo Review Texts was not running.
) else (
  echo Review Texts is stopped.
)
pause
