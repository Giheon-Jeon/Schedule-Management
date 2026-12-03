@echo off
REM ====================================================================
REM  Weekly Schedule Widget - one-time setup
REM   0) if downloaded as ZIP (no .git): link the folder to GitHub so
REM      auto-update works
REM   1) register autostart (runs at boot, no console window)
REM   2) launch the widget now
REM ====================================================================
setlocal
REM Do not run a git/python file that happens to sit in the current folder
set "NoDefaultCurrentDirectoryInExePath=1"

REM --- run from a temp copy: step 0 may rewrite this very file, and cmd
REM     misbehaves when the running batch file changes underneath it ---
if /i not "%~1"=="--from-temp" (
  copy /y "%~f0" "%TEMP%\schedule_widget_setup.bat" >nul
  "%TEMP%\schedule_widget_setup.bat" --from-temp "%~dp0"
)
set "APPDIR=%~2"
set "SCRIPT=%APPDIR%schedule_widget.pyw"
set "REPO=https://github.com/Giheon-Jeon/Schedule-Management.git"
set "PS=%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe"

call "%APPDIR%scripts\find_python.bat" || (pause & exit /b 1)
echo Using: %PYW%

REM --- 0) ZIP download has no .git: connect it to GitHub for auto-update ---
if not exist "%APPDIR%.git" (
  where git >nul 2>nul
  if errorlevel 1 (
    echo [WARN] Git was not found - the widget works, but auto-update is off.
    echo        Install Git from https://git-scm.com and run setup.bat again.
  ) else (
    echo [0/2] Linking this folder to GitHub for auto-update...
    pushd "%APPDIR%"
    git init -q
    git remote add origin %REPO%
    git fetch -q origin main && git checkout -q -f -B main origin/main
    if errorlevel 1 (
      rmdir /s /q .git
      echo [WARN] Could not reach GitHub - auto-update is off. Run setup.bat again when online.
    )
    popd
  )
)

echo [1/2] Registering autostart...
"%PY%" "%SCRIPT%" --autostart on

echo [2/2] Launching widget...
REM Start-Process (ShellExecute) so the widget does not inherit this console's
REM output pipe - otherwise "irm ... | iex" would wait until the widget exits.
REM Paths are passed as environment variables, never pasted into the command.
"%PS%" -NoProfile -ExecutionPolicy Bypass -Command "Start-Process -FilePath $env:PYW -ArgumentList ([char]34 + $env:SCRIPT + [char]34) -WorkingDirectory $env:APPDIR"

echo.
echo Done. Look at the BOTTOM-RIGHT corner of your screen.
echo   - Bring it to front any time: Ctrl+Alt+W
echo   - To disable autostart, run uninstall_autostart.bat
timeout /t 5 >nul
exit /b 0
