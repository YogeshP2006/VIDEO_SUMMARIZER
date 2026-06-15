@echo off
echo ================================================
echo    AI Video Summarizer - Setup Script
echo ================================================
echo.

:: Check Python
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Python not found. Please install Python 3.9+ from https://python.org
    pause
    exit /b 1
)
echo [OK] Python found

:: Check Node.js
node --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Node.js not found. Please install Node.js 18+ from https://nodejs.org
    pause
    exit /b 1
)
echo [OK] Node.js found

:: Check FFmpeg
ffmpeg -version >nul 2>&1
if %errorlevel% neq 0 (
    echo [WARNING] FFmpeg not found. Please install FFmpeg from https://ffmpeg.org/download.html
    echo          Add FFmpeg to your PATH environment variable.
    echo.
)
if %errorlevel% equ 0 echo [OK] FFmpeg found

echo.
echo --- Setting up Backend ---
cd backend

:: Create virtual environment
if not exist "venv" (
    echo Creating Python virtual environment...
    python -m venv venv
)

:: Activate and install
echo Installing Python dependencies...
call venv\Scripts\activate
pip install -r requirements.txt

:: Create .env from example if not exists
if not exist ".env" (
    echo Creating .env file from template...
    copy .env.example .env
    echo [NOTE] Edit backend\.env to add your API keys!
)

:: Create directories
if not exist "uploads" mkdir uploads
if not exist "outputs" mkdir outputs

cd ..

echo.
echo --- Setting up Frontend ---
cd frontend
echo Installing Node.js dependencies...
call npm install
cd ..

echo.
echo ================================================
echo    Setup Complete!
echo ================================================
echo.
echo Next steps:
echo   1. Edit backend\.env and add your AI API key
echo   2. Run: start.bat
echo.
pause
