@echo off
setlocal
cd /d "%~dp0"
if defined TELEMETRY_PYTHON goto run
set "TELEMETRY_PYTHON=%~dp0.venv\Scripts\python.exe"
if exist "%TELEMETRY_PYTHON%" goto run
:run
if not exist "%TELEMETRY_PYTHON%" (
 echo Create the virtual environment as described in README.md.
 pause
 exit /b 1
)
"%TELEMETRY_PYTHON%" -m studio %*
if errorlevel 1 pause
