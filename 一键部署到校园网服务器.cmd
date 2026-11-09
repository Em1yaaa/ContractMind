@echo off
setlocal
cd /d "%~dp0"
if errorlevel 1 goto path_error
echo.
echo ContractMind campus server deployment
echo This command checks and installs the required local runtime.
echo.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "scripts\server\deploy-one-click.ps1" %*
set "DEPLOY_EXIT=%ERRORLEVEL%"
echo.
if not "%DEPLOY_EXIT%"=="0" goto deploy_error
echo Deployment command completed.
if /I "%~1"=="-CheckOnly" exit /b 0
pause
exit /b 0
:deploy_error
echo Deployment failed. See logs\server-deployment.log.
if /I "%~1"=="-CheckOnly" exit /b %DEPLOY_EXIT%
pause
exit /b %DEPLOY_EXIT%
:path_error
echo Cannot open the project directory.
pause
exit /b 1
