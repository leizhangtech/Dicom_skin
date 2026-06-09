#!/bin/bash
# DICOM Converter - Linux/macOS Run Script
# This script converts dermatoscopic images to DICOM format

set -e  # Exit on error

echo "========================================"
echo "DICOM Converter - Dermatoscopic Images"
echo "========================================"
echo ""

# Detect OS
OS_TYPE=$(uname -s)
echo "Detected OS: $OS_TYPE"
echo ""

# Check if Python 3 is installed
if ! command -v python3 &> /dev/null; then
    echo "ERROR: Python 3 is not installed"
    echo "Please install Python 3.8 or higher:"
    echo "  - macOS: brew install python3"
    echo "  - Linux (Ubuntu/Debian): sudo apt-get install python3 python3-pip"
    echo "  - Linux (CentOS/RHEL): sudo yum install python3 python3-pip"
    exit 1
fi

# Show Python version
PYTHON_VERSION=$(python3 --version)
echo "Using $PYTHON_VERSION"
echo ""

# Check if virtual environment exists
if [ -d ".venv" ]; then
    echo "Activating .venv virtual environment..."
    source .venv/bin/activate
elif [ -d "venv" ]; then
    echo "Activating virtual environment..."
    source venv/bin/activate
else
    echo "Virtual environment not found, using system Python"
    echo "To create a virtual environment, run:"
    echo "  python3 -m venv .venv"
    echo "  source .venv/bin/activate"
    echo "  pip install -r requirements.txt"
fi

# Check if dependencies are installed
if ! python3 -c "import pydicom" 2>/dev/null; then
    echo ""
    echo "WARNING: Required dependencies not found"
    echo "Installing dependencies now..."
    pip install -r requirements.txt
    if [ $? -ne 0 ]; then
        echo "ERROR: Failed to install dependencies"
        exit 1
    fi
fi

echo ""
echo "Starting DICOM conversion..."
echo ""

# Run the converter
python3 dicom_converter.py

if [ $? -ne 0 ]; then
    echo ""
    echo "ERROR: Conversion failed"
    exit 1
fi

echo ""
echo "========================================"
echo "Conversion completed successfully!"
echo "Check the output folder for DICOM files"
echo "========================================"
echo ""
