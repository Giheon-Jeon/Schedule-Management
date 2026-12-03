@echo off
REM Weekly Schedule Widget - manual update (pull latest from GitHub + relaunch)
REM Normally handled automatically by the widget (on start, or its refresh button).
setlocal
REM Do not run a git file that happens to sit in this folder
set "NoDefaultCurrentDirectoryInExePath=1"
cd /d "%~dp0"
echo Checking GitHub for updates...
git pull --ff-only
if errorlevel 1 (
  echo.
  echo [WARN] Update failed. If you edited code locally there may be a conflict.
  pause
  exit /b 1
)
call "%~dp0scripts\find_python.bat" || (pause & exit /b 1)
start "" "%PYW%" "%~dp0schedule_widget.pyw"
echo Done. Relaunched latest version.
timeout /t 2 >nul
