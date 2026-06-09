@echo off
setlocal

set "VSCODE_EXE=%LOCALAPPDATA%\Programs\Microsoft VS Code\Code.exe"

if not exist "%VSCODE_EXE%" (
    echo ERROR: Microsoft VS Code was not found at:
    echo   %VSCODE_EXE%
    echo.
    echo Download and install it from:
    echo   https://code.visualstudio.com/
    exit /b 1
)

start "" "%VSCODE_EXE%" "%~dp0"
