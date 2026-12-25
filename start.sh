#!/bin/bash

# Quick Start Script for Payment Recovery Agent
# This script sets up and runs both backend and frontend

echo "🚀 Payment Recovery Agent - Quick Start"
echo "========================================"

# Check Python
if ! command -v python3 &> /dev/null; then
    echo "❌ Python 3 is not installed. Please install Python 3.11+"
    exit 1
fi

# Check Node
if ! command -v node &> /dev/null; then
    echo "❌ Node.js is not installed. Please install Node.js 18+"
    exit 1
fi

echo "✅ Python and Node.js found"
echo ""

# Backend Setup
echo "📦 Setting up Backend..."
cd backend

if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
fi

source venv/bin/activate  # On Windows: venv\Scripts\activate

echo "Installing Python dependencies..."
pip install -q -r requirements.txt

if [ ! -f ".env" ]; then
    echo "⚠️  .env file not found. Copying from .env.example..."
    cp .env.example .env
    echo "Edit backend/.env and set API_OPERATOR_TOKEN to use the dashboard and seed demo data."
    echo 'Generate a token with: python3 -c "import secrets; print(secrets.token_hex(32))"'
    echo "Provider keys are optional:"
    echo "   - RAZORPAY_KEY_ID=rzp_test_xxxxx"
    echo "   - RAZORPAY_KEY_SECRET=xxxxx"
    echo "   - GEMINI_API_KEY=xxxxx"
    echo ""
    echo "Press Enter to continue once you have set your access token..."
    read
fi

cd ..

# Frontend Setup
echo ""
echo "📦 Setting up Frontend..."
cd frontend

if [ ! -d "node_modules" ]; then
    echo "Installing Node dependencies..."
    npm install
fi

cd ..

echo ""
echo "✅ Setup complete!"
echo ""
echo "🎯 Starting services..."
echo ""

# Start backend in background
echo "Starting backend on http://127.0.0.1:8000..."
cd backend
source venv/bin/activate
uvicorn app.main:app --host 127.0.0.1 --port 8000 &
BACKEND_PID=$!

# Wait for backend to start
sleep 3

# Seed data
echo "Seeding database with 70 transactions..."
if python -c "import httpx; from app.config import settings; token = settings.API_OPERATOR_TOKEN; exit(1) if token is None else httpx.post('http://127.0.0.1:8000/api/seed', headers={'Authorization': 'Bearer ' + token.get_secret_value()}, trust_env=False).raise_for_status()"; then
    echo "✅ Database seeded"
else
    echo "Demo data was not seeded. Set API_OPERATOR_TOKEN in backend/.env before startup, or sign in as an operator to seed from the dashboard."
fi
cd ..

echo ""
echo "Starting frontend on http://127.0.0.1:3000..."
cd frontend
npm run dev -- --hostname 127.0.0.1 --port 3000 &
FRONTEND_PID=$!
cd ..

echo ""
echo "========================================"
echo "🎉 Payment Recovery Agent is running!"
echo "========================================"
echo ""
echo "Frontend: http://127.0.0.1:3000"
echo "Backend API: http://127.0.0.1:8000"
echo "API Docs: http://127.0.0.1:8000/docs"
echo ""
echo "Press Ctrl+C to stop both services"
echo ""

# Wait for Ctrl+C
trap "echo ''; echo 'Stopping services...'; kill $BACKEND_PID $FRONTEND_PID; exit" INT
wait
