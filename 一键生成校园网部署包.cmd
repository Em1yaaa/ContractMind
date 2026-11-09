@echo off
setlocal
cd /d "%~dp0"
if errorlevel 1 goto path_error
echo.
echo ContractMind campus server package builder
echo The package includes a local database snapshot and offline runtimes.
echo.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "scripts\prepare-server-package.ps1" %*
set "PACKAGE_EXIT=%ERRORLEVEL%"
echo.
if not "%PACKAGE_EXIT%"=="0" goto package_error
echo Package created: dist-deploy\ContractMind-Server.zip
pause
exit /b 0
:package_error
echo Package creation failed. See the error above.
pause
exit /b %PACKAGE_EXIT%
:path_error
echo Cannot open the project directory.
pause
exit /b 1
