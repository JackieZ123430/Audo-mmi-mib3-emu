@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
set "py=python.exe"
if exist ".venv\Scripts\python.exe" set "py=.venv\Scripts\python.exe"
"%py%" -X utf8 -B preflight.py
if errorlevel 1 goto failed
"%py%" -X utf8 -B mmi.py --car 58100
if not errorlevel 1 exit /b 0
:failed
pause
exit /b 1
