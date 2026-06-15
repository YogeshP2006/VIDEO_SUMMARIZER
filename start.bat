@echo off
echo ================================================
echo    AI Video Summarizer - Starting...
echo ================================================
echo.

:: Start Backend
echo Starting Flask backend on port 5000...
cd backend
start "Video Summarizer - Backend" cmd /k "call venv\Scripts\activate && python app.py"
cd ..

:: Wait for backend to start
timeout /t 3 /nobreak >nul

:: Start Frontend
echo Starting React frontend on port 3000...
cd frontend
start "Video Summarizer - Frontend" cmd /k "npm run dev"
cd ..

echo.
echo ================================================
echo    Application is starting!
echo    Backend:  http://localhost:5000
echo    Frontend: http://localhost:3000
echo ================================================
echo.
echo Open http://localhost:3000 in your browser.
echo Close both terminal windows to stop the app.
echo.
pause
