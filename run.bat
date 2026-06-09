@echo off
REM DICOM Converter - Windows Run Script
REM This script converts dermatoscopic images to DICOM format

echo ========================================
echo DICOM Converter - Dermatoscopic Images
echo ========================================
echo.

REM Check if Python is installed
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python is not installed or not in PATH
    echo Please install Python 3.8 or higher from https://python.org
    pause
    exit /b 1
)

REM Check if virtual environment exists
if exist ".venv\Scripts\activate.bat" (
    echo Activating .venv virtual environment...
    call .venv\Scripts\activate.bat
) else if exist "venv\Scripts\activate.bat" (
    echo Activating virtual environment...
    call venv\Scripts\activate.bat
) else (
    echo Virtual environment not found, using system Python
    echo To create a virtual environment, run:
    echo   python -m venv venv
    echo   .venv\Scripts\activate
    echo   pip install -r requirements.txt
)

REM Check if dependencies are installed
python -c "import pydicom" >nul 2>&1
if errorlevel 1 (
    echo.
    echo WARNING: Required dependencies not found
    echo Installing dependencies now...
    pip install -r requirements.txt
    if errorlevel 1 (
        echo ERROR: Failed to install dependencies
        pause
        exit /b 1
    )
)

echo.
echo Starting DICOM conversion...
echo.

REM Run the converter
python dicom_converter.py

if errorlevel 1 (
    echo.
    echo ERROR: Conversion failed
    pause
    exit /b 1
)

echo.
echo ========================================
echo Conversion completed successfully!
echo Check the output folder for DICOM files
echo ========================================
echo.
pause
