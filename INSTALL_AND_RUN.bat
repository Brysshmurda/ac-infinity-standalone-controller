@echo off
cd /d "%~dp0"
echo ========================================
echo AC Infinity Controller - Setup
echo ========================================
echo.

:: Check if venv exists
if not exist ".venv" (
    echo [1/3] Creating virtual environment...
    python -m venv .venv
    if errorlevel 1 (
        echo ERROR: Failed to create virtual environment
        echo Please ensure Python is installed
        pause
        exit /b 1
    )
    echo Virtual environment created successfully!
    echo.
) else (
    echo [1/3] Virtual environment already exists
    echo.
)

:: Install/update packages
echo [2/3] Installing required packages...
.venv\Scripts\python.exe -m pip install --upgrade pip --quiet
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 (
    echo ERROR: Failed to install packages
    pause
    exit /b 1
)
echo Packages installed successfully!
echo.

:: Launch the app
echo [3/3] Launching AC Infinity Controller...
echo.
echo The app is starting...
echo You can close this window - the app will run in the background
echo Look for the blue icon in your system tray!
echo.
timeout /t 2 /nobreak >nul
start "" ".venv\Scripts\pythonw.exe" "simple_gui_enhanced.py"

echo.
echo ========================================
echo Setup Complete!
echo ========================================
echo.
echo The app is now running in the background.
echo Check your system tray for the AC Infinity icon.
echo.
echo To launch again: Double-click "Launch AC Infinity.bat"
echo.
timeout /t 5
exit
