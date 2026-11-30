@echo off
cd /d "%~dp0"
powershell.exe -NoProfile -WindowStyle Hidden -Command "$waystarShell = New-Object -ComObject WScript.Shell; if ($waystarShell.AppActivate('Waystar Claim Checker')) { exit 0 }; exit 1"
if not errorlevel 1 exit /b 0
if exist "dist\Waystar Claim Checker.exe" (
  start "" "dist\Waystar Claim Checker.exe"
  exit /b 0
)
if not exist ".venv\Scripts\python.exe" (
  echo Follow the Python setup steps in README.md first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" main.py
if errorlevel 1 pause
