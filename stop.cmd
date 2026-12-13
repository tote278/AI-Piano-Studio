@echo off
setlocal DisableDelayedExpansion
cd /d "%~dp0"
".venv\Scripts\python.exe" scripts\launch.py stop
if errorlevel 1 (
  if not "%PIANO_NO_BROWSER%"=="1" pause
  exit /b 1
)
