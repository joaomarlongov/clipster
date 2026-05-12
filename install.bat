@echo off
setlocal

set SCRIPT_DIR=%~dp0
set VENV=%SCRIPT_DIR%.venv

echo ==> Checking Python...
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python not found. Install Python 3.10+ from https://python.org
    pause
    exit /b 1
)

echo ==> Creating virtual environment...
python -m venv "%VENV%"

echo ==> Installing Clipster...
"%VENV%\Scripts\pip" install -e "%SCRIPT_DIR%"

echo ==> Setting up autostart on login...
powershell -Command ^
  "$ws = New-Object -ComObject WScript.Shell;" ^
  "$startup = $ws.SpecialFolders('Startup');" ^
  "$s = $ws.CreateShortcut($startup + '\Clipster.lnk');" ^
  "$s.TargetPath = '%VENV%\Scripts\clipster.exe';" ^
  "$s.Save()"

echo.
echo Done! Clipster will start automatically on next login.
echo To run now: "%VENV%\Scripts\clipster.exe"
pause
