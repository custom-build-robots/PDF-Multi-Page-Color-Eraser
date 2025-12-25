#!/bin/bash

# PDF Multi-Page Color Eraser Installation Script
# This script sets up the environment for the PDF Color Eraser web application
# Designed for installation on Ubuntu/Debian Linux systems
#
# Developed with CURSOR AI assistance
# https://cursor.sh/

set -e  # Exit on any error

echo "=========================================="
echo "PDF Multi-Page Color Eraser Installation"
echo "=========================================="
echo ""
echo "This script installs the PDF Color Eraser web application."
echo "The application will be accessible via web browser after installation."
echo ""
echo "Developed with CURSOR AI assistance"
echo ""

# Step 1: Check and install system dependencies
echo ""
echo "Step 1: Checking system dependencies..."
echo "Note: If you see CD-ROM repository errors, they can be safely ignored."
echo ""

if ! command -v python3 &> /dev/null; then
    echo "Installing python3..."
    sudo apt-get update || true  # Continue even if CD-ROM repository errors occur
    sudo apt-get install -y python3
fi

# Detect Python version for version-specific venv package
PYTHON_VERSION=$(python3 --version 2>&1 | cut -d' ' -f2 | cut -d'.' -f1,2)
PYTHON_MAJOR=$(echo $PYTHON_VERSION | cut -d'.' -f1)
PYTHON_MINOR=$(echo $PYTHON_VERSION | cut -d'.' -f2)

# Check if venv module is available and working by actually trying to create one
TEST_VENV="/tmp/test_venv_$$"
VENV_WORKS=false

# Try to create a test venv to verify it works
if python3 -m venv "$TEST_VENV" 2>/dev/null; then
    VENV_WORKS=true
    rm -rf "$TEST_VENV" 2>/dev/null || true
fi

# Install venv package if needed
if [ "$VENV_WORKS" = false ]; then
    echo "Installing python${PYTHON_MAJOR}.${PYTHON_MINOR}-venv package..."
    sudo apt-get update || true  # Continue even if CD-ROM repository errors occur
    # Try version-specific package first, fall back to generic
    if ! sudo apt-get install -y python${PYTHON_MAJOR}.${PYTHON_MINOR}-venv 2>/dev/null; then
        echo "Version-specific package not found, trying generic python3-venv..."
        sudo apt-get install -y python3-venv
    fi
    
    # Verify installation worked by trying to create venv again
    if python3 -m venv "$TEST_VENV" 2>/dev/null; then
        VENV_WORKS=true
        rm -rf "$TEST_VENV" 2>/dev/null || true
        echo "Virtual environment support verified."
    else
        echo "ERROR: Failed to install python3-venv. Please install manually:"
        echo "  sudo apt-get install -y python${PYTHON_MAJOR}.${PYTHON_MINOR}-venv"
        exit 1
    fi
fi

# Check for poppler-utils (required for pdf2image)
if ! command -v pdftoppm &> /dev/null; then
    echo "Installing poppler-utils (required for PDF processing)..."
    sudo apt-get update || true  # Continue even if CD-ROM repository errors occur
    sudo apt-get install -y poppler-utils
fi

# Check for libopencv dependencies
if ! dpkg -l | grep -q libopencv; then
    echo "Installing OpenCV system libraries..."
    sudo apt-get update || true  # Continue even if CD-ROM repository errors occur
    sudo apt-get install -y libopencv-dev python3-opencv || echo "Note: OpenCV will be installed via pip"
fi

echo "System dependencies check complete."

# Step 2: Create Python virtual environment
echo ""
echo "Step 2: Creating Python virtual environment..."

if [ -d "venv_pdf_cleaner" ]; then
    echo "Virtual environment already exists. Removing old one..."
    rm -rf venv_pdf_cleaner
fi

# Use Python 3.8+ (required for modern packages)
if command -v python3.10 &> /dev/null; then
    echo "Using Python 3.10..."
    python3.10 -m venv venv_pdf_cleaner
elif command -v python3.9 &> /dev/null; then
    echo "Using Python 3.9..."
    python3.9 -m venv venv_pdf_cleaner
elif command -v python3.8 &> /dev/null; then
    echo "Using Python 3.8..."
    python3.8 -m venv venv_pdf_cleaner
elif command -v python3 &> /dev/null; then
    PYTHON_VERSION=$(python3 --version | cut -d' ' -f2 | cut -d'.' -f1,2)
    echo "Using default python3 (version $PYTHON_VERSION)..."
    python3 -m venv venv_pdf_cleaner
else
    echo "Error: Python 3 not found. Please install Python 3.8 or later."
    exit 1
fi

echo "Virtual environment 'venv_pdf_cleaner' created."

# Step 3: Activate virtual environment
echo ""
echo "Step 3: Activating virtual environment..."
source venv_pdf_cleaner/bin/activate

# Step 4: Upgrade pip
echo ""
echo "Step 4: Upgrading pip..."
pip install --upgrade pip

# Step 5: Install Python dependencies
echo ""
echo "Step 5: Installing Python dependencies..."

# Check if requirements.txt exists
if [ -f "requirements.txt" ]; then
    echo "Installing dependencies from requirements.txt..."
    pip install -r requirements.txt
else
    echo "ERROR: requirements.txt not found in current directory."
    echo "Please run this script from the PDF cleaner project root directory."
    exit 1
fi

echo "Python dependencies installation complete."

# Step 6: Verify installation
echo ""
echo "Step 6: Verifying installation..."

# Check if gradio_calibration_app.py exists
if [ ! -f "gradio_calibration_app.py" ]; then
    echo "WARNING: gradio_calibration_app.py not found. Make sure you're in the correct directory."
fi

# Test import of key modules
echo "Testing Python module imports..."
python3 -c "import cv2; import numpy; import gradio; from pdf2image import convert_from_path; print('All modules imported successfully!')" || {
    echo "WARNING: Some modules failed to import. Check the error messages above."
}

# Deactivate virtual environment
deactivate

echo ""
echo "=========================================="
echo "Installation Complete!"
echo "=========================================="

echo ""
echo "=========================================="
echo "How to Run the Application"
echo "=========================================="
echo ""
echo "1. Activate the virtual environment:"
echo "   source venv_pdf_cleaner/bin/activate"
echo ""
echo "2. Start the web application:"
echo "   python gradio_calibration_app.py"
echo ""
echo "   The web interface will be available at:"
echo "   http://localhost:5234"
echo ""
echo "   To access from other devices on your network:"
echo "   http://<your-server-ip>:5234"
echo ""
echo "3. Stop the application:"
echo "   Press Ctrl+C in the terminal"
echo ""
echo "=========================================="
echo "Systemd Service Setup (Optional)"
echo "=========================================="
echo ""
echo "To set up the application as a systemd service for auto-start:"
echo ""
echo "1. See README.md for detailed systemd service setup instructions"
echo "2. Or use the template: pdf-cleaner.service.template (if available)"
echo ""
echo "=========================================="
echo "Important Notes"
echo "=========================================="
echo ""
echo "- The application listens on all network interfaces (0.0.0.0)"
echo "- Default port is 5234 (configurable in gradio_calibration_app.py)"
echo "- Uploaded files are temporarily stored in system temp directory"
echo "- Cleaned files are saved with '_clean' suffix before the extension"
echo "- Supported formats: PDF, PNG, JPG, JPEG, BMP, TIFF, GIF"
echo ""
echo "=========================================="
echo "Troubleshooting"
echo "=========================================="
echo ""
echo "If you encounter issues:"
echo "1. Make sure poppler-utils is installed: sudo apt-get install poppler-utils"
echo "2. Check Python version: python3 --version (should be 3.8+)"
echo "3. Verify virtual environment is activated before running"
echo "4. Check firewall settings if accessing from remote devices"
echo ""
echo "=========================================="
echo "Resources"
echo "=========================================="
echo ""
echo "Developed with CURSOR AI assistance"
echo "CURSOR: https://cursor.sh/"
echo ""
echo "=========================================="

