@echo off
chcp 65001 >nul
setlocal
set "py=python.exe"
if exist "%~dp0.venv\Scripts\python.exe" set "py=%~dp0.venv\Scripts\python.exe"
if "%~1"=="" (
  "%py%" -B -X utf8 "%~dp0check_firmware.py"
) else (
  "%py%" -B -X utf8 "%~dp0check_firmware.py" "%~f1"
)
set "rc=%ERRORLEVEL%"
pause
exit /b %rc%
