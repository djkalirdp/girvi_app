@echo off
title Girvi Manager
color 0A

echo =====================================================
echo        GIRVI MANAGER - Starting...
echo =====================================================
echo.

:: Check Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python not found!
    echo Please install Python from https://python.org
    echo Make sure to check "Add Python to PATH" during install.
    pause
    exit /b
)

echo [OK] Python found.

:: Go to script directory
cd /d "%~dp0"

:: Install dependencies if needed
echo.
echo [INFO] Checking dependencies...
pip install flask python-dateutil --quiet --break-system-packages 2>nul
pip install flask python-dateutil --quiet 2>nul
echo [OK] Dependencies ready.

:: Initialize DB and start app
echo.
echo [INFO] Starting Girvi Manager...
echo.
echo =====================================================
echo   Open your browser and go to:
echo   http://localhost:5000
echo.
echo   Default Login:
echo   Username : admin
echo   Password : admin123
echo.
echo   Press Ctrl+C to stop the server.
echo =====================================================
echo.

start "" "http://localhost:5000"
python app.py

pause
