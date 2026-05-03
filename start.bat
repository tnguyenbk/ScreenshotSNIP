@echo off
:: ScreenshotSNIP Launcher
:: Checks dependencies on first run, then launches silently

cd /d "%~dp0"

:: Check Python
python --version >nul 2>&1
if errorlevel 1 (
    echo Python not found. Please install Python 3.10+ from python.org
    pause
    exit /b 1
)

:: Check and install missing deps
python -c "import PyQt5, PIL, mss, keyboard, darkdetect" >nul 2>&1
if errorlevel 1 (
    echo Installing dependencies...
    pip install PyQt5 Pillow mss keyboard darkdetect
    echo Done.
)

:: Launch without terminal window
start "" pythonw main.pyw
