@echo off
setlocal
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\contractmind-control.ps1" -Action Start -Mode Auto -LocalFrontendPort 5174 -LocalBackendPort 8001 -OpenBrowser
set "RESULT=%ERRORLEVEL%"
if not "%RESULT%"=="0" (
  echo.
  echo ContractMind failed to start. Check the logs directory.
  pause
  exit /b %RESULT%
)
echo.
echo ContractMind started successfully.
ping 127.0.0.1 -n 3 >nul
exit /b 0
