@echo off
REM Weekly Schedule Widget - start automatically when Windows starts
setlocal
call "%~dp0scripts\find_python.bat" || (pause & exit /b 1)
"%PY%" "%~dp0schedule_widget.pyw" --autostart on
pause
