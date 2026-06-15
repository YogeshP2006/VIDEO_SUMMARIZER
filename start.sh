#!/bin/bash
echo "================================================"
echo "   AI Video Summarizer - Starting..."
echo "================================================"
echo

# Start Backend
echo "Starting Flask backend on port 5000..."
cd backend
source venv/bin/activate
python app.py &
BACKEND_PID=$!
cd ..

sleep 2

# Start Frontend
echo "Starting React frontend on port 3000..."
cd frontend
npm run dev &
FRONTEND_PID=$!
cd ..

echo
echo "================================================"
echo "   Application is running!"
echo "   Backend:  http://localhost:5000"
echo "   Frontend: http://localhost:3000"
echo "================================================"
echo
echo "Press Ctrl+C to stop."

# Handle Ctrl+C
trap "kill $BACKEND_PID $FRONTEND_PID 2>/dev/null; exit" INT
wait
