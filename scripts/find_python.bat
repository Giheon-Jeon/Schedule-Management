@echo off
REM Sets PY (python.exe) and PYW (pythonw.exe) to real paths - not the Microsoft Store alias.
REM Usage from another .bat:   call "%~dp0scripts\find_python.bat" || exit /b 1
REM Do not run a python/py file that happens to sit in the current folder
set "NoDefaultCurrentDirectoryInExePath=1"
set "PY="
set "PYW="
for /f "delims=" %%i in ('python -c "import sys;print(sys.executable)" 2^>nul') do set "PY=%%i"
if not defined PY for /f "delims=" %%i in ('py -3 -c "import sys;print(sys.executable)" 2^>nul') do set "PY=%%i"
if not defined PY (
  echo [ERROR] Python was not found. Install Python 3 from https://www.python.org and retry.
  exit /b 1
)
for %%i in ("%PY%") do set "PYW=%%~dpipythonw.exe"
if not exist "%PYW%" set "PYW=%PY%"
exit /b 0
