
@echo off
setlocal
title Accounting System Updater

cd /d "%~dp0"

echo.
echo ==========================================
echo       ACCOUNTING SYSTEM UPDATER
echo ==========================================
echo.

if not exist "%~dp0update.ps1" (
    echo ERROR: update.ps1 not found.
    pause
    exit /b 1
)

powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0update.ps1"

set "RESULT=%ERRORLEVEL%"

echo.
if not "%RESULT%"=="0" (
    echo UPDATE FAILED. Error code: %RESULT%
) else (
    echo UPDATE PROCESS FINISHED.
)

echo.
pause
endlocal
