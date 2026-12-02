@echo off
REM Weekly Schedule Widget - run now (no console window)
setlocal
call "%~dp0scripts\find_python.bat" || (pause & exit /b 1)
start "" "%PYW%" "%~dp0schedule_widget.pyw"
