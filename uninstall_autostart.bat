@echo off
REM Weekly Schedule Widget - stop starting automatically with Windows
setlocal
call "%~dp0scripts\find_python.bat" || (pause & exit /b 1)
"%PY%" "%~dp0schedule_widget.pyw" --autostart off
pause
