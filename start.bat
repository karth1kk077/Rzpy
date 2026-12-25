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
    echo Edit backend\.env and set API_OPERATOR_TOKEN to use the dashboard and seed demo data.
    echo Generate a token with: python -c "import secrets; print(secrets.token_hex(32))"
    echo Provider keys are optional:
    echo   - RAZORPAY_KEY_ID=rzp_test_xxxxx
    echo   - RAZORPAY_KEY_SECRET=xxxxx
    echo   - GEMINI_API_KEY=xxxxx
    echo.
    echo Press any key to continue once you have set your access token...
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
echo Starting backend on http://127.0.0.1:8000...
cd backend
start /b cmd /c "venv\Scripts\activate.bat && uvicorn app.main:app --host 127.0.0.1 --port 8000"

REM Wait for backend to start
timeout /t 5 /nobreak >nul

REM Seed data
echo Seeding database with 70 transactions...
python -c "import httpx; from app.config import settings; token = settings.API_OPERATOR_TOKEN; exit(1) if token is None else httpx.post('http://127.0.0.1:8000/api/seed', headers={'Authorization': 'Bearer ' + token.get_secret_value()}, trust_env=False).raise_for_status()"
if errorlevel 1 (
    echo Demo data was not seeded. Set API_OPERATOR_TOKEN in backend\.env before startup, or sign in as an operator to seed from the dashboard.
) else (
    echo Database seeded
)
cd ..
echo.

REM Start frontend
echo Starting frontend on http://127.0.0.1:3000...
cd frontend
start /b cmd /c "npm run dev -- --hostname 127.0.0.1 --port 3000"
cd ..

echo.
echo ========================================
echo Payment Recovery Agent is running!
echo ========================================
echo.
echo Frontend: http://127.0.0.1:3000
echo Backend API: http://127.0.0.1:8000
echo API Docs: http://127.0.0.1:8000/docs
echo.
echo Press any key to open the dashboard in your browser...
pause >nul

start http://127.0.0.1:3000

echo.
echo Both services are running in the background.
echo Close their respective command windows to stop them.
echo.
pause
