@echo off
echo ========================================================
echo Starting AI Stock Intelligence Platform Development Servers
echo ========================================================

echo 1. Launching FastAPI Backend on http://localhost:8000...
start "FastAPI Backend" cmd /k "cd backend && venv\Scripts\python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000"

echo 2. Launching React Frontend on http://localhost:5173...
start "React Frontend" cmd /k "cd frontend && npm run dev"

echo ========================================================
echo Services are launching. Keep this window open if needed.
echo ========================================================
pause
