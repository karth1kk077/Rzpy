@echo off
REM Quick Start Script for Payment Recovery Agent (Windows)
REM This script sets up and runs both backend and frontend

echo ========================================
echo Payment Recovery Agent - Quick Start
echo ========================================
echo.

REM Check Python
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo Error: Python is not installed. Please install Python 3.11+
    pause
    exit /b 1
)

REM Check Node
node --version >nul 2>&1
if %errorlevel% neq 0 (
    echo Error: Node.js is not installed. Please install Node.js 18+
    pause
    exit /b 1
)

echo Python and Node.js found
echo.

REM Backend Setup
echo Setting up Backend...
cd backend

if not exist "venv" (
    echo Creating virtual environment...
    python -m venv venv
)

call venv\Scripts\activate.bat

echo Installing Python dependencies...
pip install -q -r requirements.txt

if not exist ".env" (
    echo .env file not found. Copying from .env.example...
    copy .env.example .env
    echo.
    echo IMPORTANT: Please edit backend\.env and add your API keys:
    echo   - RAZORPAY_KEY_ID=rzp_test_xxxxx
    echo   - RAZORPAY_KEY_SECRET=xxxxx
    echo   - GEMINI_API_KEY=xxxxx
    echo.
    echo Press any key to continue (the app will run in mock mode without keys)...
    pause >nul
)

cd ..

REM Frontend Setup
echo.
echo Setting up Frontend...
cd frontend

if not exist "node_modules" (
    echo Installing Node dependencies...
    call npm install
)

cd ..

echo.
echo Setup complete!
echo.
echo Starting services...
echo.

REM Start backend
echo Starting backend on http://localhost:8000...
cd backend
start /b cmd /c "venv\Scripts\activate.bat && uvicorn app.main:app --host 0.0.0.0 --port 8000"
cd ..

REM Wait for backend to start
timeout /t 5 /nobreak >nul

REM Seed data
echo Seeding database with 60 transactions...
curl -X POST http://localhost:8000/api/seed?count=60 -s >nul 2>&1
echo Database seeded
echo.

REM Start frontend
echo Starting frontend on http://localhost:3000...
cd frontend
start /b cmd /c "npm run dev"
cd ..

echo.
echo ========================================
echo Payment Recovery Agent is running!
echo ========================================
echo.
echo Frontend: http://localhost:3000
echo Backend API: http://localhost:8000
echo API Docs: http://localhost:8000/docs
echo.
echo Press any key to open the dashboard in your browser...
pause >nul

start http://localhost:3000

echo.
echo Both services are running in the background.
echo Close their respective command windows to stop them.
echo.
pause
