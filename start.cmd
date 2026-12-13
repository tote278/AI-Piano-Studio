@echo off
setlocal DisableDelayedExpansion
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  py -3.12 -m venv .venv
  if errorlevel 1 goto :failed
)
".venv\Scripts\python.exe" -c "import fastapi,uvicorn,quickjs" >nul 2>&1
if errorlevel 1 (
  ".venv\Scripts\python.exe" -m pip --disable-pip-version-check install --no-index --find-links=vendor\windows-py312 --require-hashes -r vendor\requirements-windows.lock
  if errorlevel 1 goto :failed
)
".venv\Scripts\python.exe" scripts\launch.py start
if errorlevel 1 goto :failed
exit /b 0
:failed
echo Startup failed. See INSTALLATION.md or launcher-errors.log.
if not "%PIANO_NO_BROWSER%"=="1" pause
exit /b 1
