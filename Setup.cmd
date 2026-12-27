@echo off
setlocal
chcp 65001 >nul
set "archive="
if not "%~1"=="" set "archive=%~f1"
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    python.exe -c "import sys; sys.exit(0 if sys.version_info >= (3,12) else 1)"
    if errorlevel 1 (
        echo Python 3.12+ required. Tested on Windows x64 with Python 3.14.
        goto failed
    )
    python.exe -m venv .venv
    if errorlevel 1 goto failed
)
set "py=.venv\Scripts\python.exe"
"%py%" -m pip install --disable-pip-version-check -r requirements-import.txt
if errorlevel 1 goto failed
if defined archive (
    "%py%" -X utf8 -B import_firmware.py "%archive%"
) else (
    "%py%" -X utf8 -B import_firmware.py
)
if errorlevel 1 goto failed
"%py%" -X utf8 -B preflight.py
if errorlevel 1 goto failed
echo Ready. Run start-A6.cmd or start-Q7.cmd.
pause
exit /b 0
:failed
echo Setup did not finish. See the message above.
pause
exit /b 1
