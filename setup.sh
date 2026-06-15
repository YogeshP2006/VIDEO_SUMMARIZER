#!/bin/bash
echo "================================================"
echo "   AI Video Summarizer - Setup Script"
echo "================================================"
echo

# Check Python
if ! command -v python3 &> /dev/null; then
    echo "[ERROR] Python3 not found. Please install Python 3.9+"
    exit 1
fi
echo "[OK] Python3 found"

# Check Node.js
if ! command -v node &> /dev/null; then
    echo "[ERROR] Node.js not found. Please install Node.js 18+"
    exit 1
fi
echo "[OK] Node.js found"

# Check FFmpeg
if ! command -v ffmpeg &> /dev/null; then
    echo "[WARNING] FFmpeg not found. Please install FFmpeg."
else
    echo "[OK] FFmpeg found"
fi

echo
echo "--- Setting up Backend ---"
cd backend

# Create virtual environment
if [ ! -d "venv" ]; then
    echo "Creating Python virtual environment..."
    python3 -m venv venv
fi

# Activate and install
echo "Installing Python dependencies..."
source venv/bin/activate
pip install -r requirements.txt

# Create .env from example if not exists
if [ ! -f ".env" ]; then
    echo "Creating .env file from template..."
    cp .env.example .env
    echo "[NOTE] Edit backend/.env to add your API keys!"
fi

# Create directories
mkdir -p uploads outputs

cd ..

echo
echo "--- Setting up Frontend ---"
cd frontend
echo "Installing Node.js dependencies..."
npm install
cd ..

echo
echo "================================================"
echo "   Setup Complete!"
echo "================================================"
echo
echo "Next steps:"
echo "  1. Edit backend/.env and add your AI API key"
echo "  2. Run: ./start.sh"
