@echo off
REM Review Texts: starts the app on this PC. Double-click this file to run it.
title ReviewTexting
cd /d "%~dp0"

echo.
echo  Review Texts - starting up
echo  -------------------------
echo.

REM 1. Find Python 3 (the python.org installer, with "Add to PATH" ticked).
where py >nul 2>nul
if %errorlevel%==0 (
  set PY=py -3
) else (
  where python >nul 2>nul
  if %errorlevel%==0 (
    set PY=python
  ) else (
    echo  Python is not installed on this PC.
    echo  Install Python 3.12 from https://www.python.org/downloads/
    echo  Tick "Add python.exe to PATH" during install, then run this file again.
    echo.
    pause
    exit /b 1
  )
)

REM 2. Create the private Python environment the first time only.
if not exist ".venv\Scripts\python.exe" (
  echo  First-time setup: creating the app environment...
  %PY% -m venv .venv
  if errorlevel 1 (
    echo  Could not create the environment. Ask your IT helper.
    pause
    exit /b 1
  )
)

call ".venv\Scripts\activate.bat"

REM 3. Install the app's parts (quick after the first time).
python -m pip install --quiet --disable-pip-version-check -r requirements.txt
if errorlevel 1 (
  echo  Could not install the parts the app needs. Check the internet connection and try again.
  pause
  exit /b 1
)

REM 4. Create the .env file with secret keys the first time.
python scripts\make_env.py

REM 5. Open the browser shortly after the app starts, then run the app.
start "" cmd /c "timeout /t 4 /nobreak >nul & start http://localhost:8000"
python run_app.py
pause
