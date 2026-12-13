@echo off
setlocal
for %%I in ("%~dp0..\..\..") do set "repo=%%~fI"
set "lab=deploy/homelab/scripts/home_lab.sh"
set "launcher=deploy/homelab/launcher/launch.sh"
if /i "%~1"=="--start" goto start_local
if /i "%~1"=="--status" goto show_status

call :launcher local
if errorlevel 1 echo Local startup did not fully pass. See the status above.

echo 1. Mo Portainer
echo 2. Mo Uptime Kuma
echo 3. Mo Piano Studio
echo 4. Kiem tra trang thai
echo 5. Kiem tra tai nguyen
echo 6. Xem log monitoring
echo 7. Xem ke hoach backup
echo 8. Mo demo public qua security gate
echo 9. Dong demo public
choice /C 1234567890 /N /M "Chon muc (0 de thoat): "
set "selection=%ERRORLEVEL%"
if "%selection%"=="1" start "" "https://localhost:9446"
if "%selection%"=="2" start "" "http://127.0.0.1:3001/dashboard"
if "%selection%"=="3" start "" "https://localhost:9448"
if "%selection%"=="4" call :launcher status
if "%selection%"=="5" call :lab resource-summary
if "%selection%"=="6" call :lab logs
if "%selection%"=="7" call :lab backup-plan
if "%selection%"=="8" goto open_demo
if "%selection%"=="9" goto stop_demo
goto :eof

:lab
wsl.exe -d Ubuntu-24.04 --cd "%repo%" --exec bash "%lab%" %1
exit /b %ERRORLEVEL%

:launcher
wsl.exe -d Ubuntu-24.04 --cd "%repo%" --exec /usr/bin/bash "%launcher%" %1
exit /b %ERRORLEVEL%

:start_local
call :launcher local
exit /b %ERRORLEVEL%

:show_status
call :launcher status
exit /b %ERRORLEVEL%

:open_demo
choice /C YN /N /M "Open temporary public demo through Cloudflare? [Y/N]: "
if not "%ERRORLEVEL%"=="1" goto :eof
call :launcher public
pause
exit /b

:stop_demo
echo Pause Quick Tunnel monitor in Kuma before closing ingress. The current public URL will expire.
choice /C YN /N /M "Close the public demo now? [Y/N]: "
if not "%ERRORLEVEL%"=="1" goto :eof
call :launcher close
exit /b %ERRORLEVEL%
