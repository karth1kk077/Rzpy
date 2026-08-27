# Payment Recovery Agent — Razorpay AI Buildathon 2026


An AI-powered payment failure and checkout abandonment recovery system built for Razorpay's test-mode APIs. The agent watches failed payments, diagnoses root causes, decides recovery actions within strict guardrails, executes them, and measures money recovered — with a complete audit trail.

## 🎯 The Problem

X% of Razorpay merchant revenue silently leaks through failed payments and abandoned checkouts. Most of it is recoverable, but nobody's watching.

## 🚀 The Solution

An autonomous agent that:
1. **DIAGNOSE** — Classifies root cause (insufficient funds, 3DS failure, gateway timeout, abandonment, risk flag, unknown)
2. **DECIDE** — Picks intervention based on policy rules + guardrails
3. **ACT** — Executes retry, payment link, nudge, or escalation
4. **MEASURE** — Reports ₹ recovered, recovery rate %, exceptions

## 🏗️ Architecture

```
Frontend (Next.js + Tailwind)
  ↓
Backend API (FastAPI)
  ↓
Agent Engine (Gemini + Rules)
  ↓
Guardrail Engine → Action Executor → Razorpay Test APIs
  ↓
Audit Log (append-only)
```

**Key Design Principles:**
- **LLM for judgment, rules for control** — Gemini diagnoses, deterministic rules enforce guardrails
- **Explainable** — Every decision logged with reasoning
- **Bounded** — Max 3 attempts, 6h cooldown, 7-day age limit
- **Gated** — Risk-flagged transactions escalate to humans, never auto-recovered

## 📊 Features

✅ **Dashboard** — Batch metrics: total at risk, recovered amount, recovery rate %, exceptions  
✅ **Live Feed** — Real-time transaction stream with auto-refresh  
✅ **Transaction Timeline** — Full audit trail showing diagnose → decide → act flow  
✅ **Razorpay Integration** — Real test-mode payment link creation  
✅ **Policy Engine** — Configurable rules with priority ordering  
✅ **Guardrails** — Hard stops on opt-out, refunds, max attempts, cooldowns, age  
✅ **Audit Trail** — Append-only log of every agent decision  

## 🛠️ Tech Stack

| Layer | Technology |
|---|---|
| Frontend | Next.js 14, TypeScript, Tailwind CSS |
| Backend | FastAPI, Python 3.11+ |
| Database | SQLite (async via aiosqlite) |
| AI | Google Gemini (gemini-1.5-flash) |
| Payments | Razorpay Test Mode API |
| Deployment | Vercel (frontend), Railway/Render (backend) |

## 🚦 Quick Start

### Prerequisites
- Python 3.11+
- Node.js 18+
- Razorpay Test Mode API Keys ([get them here](https://dashboard.razorpay.com/app/keys))
- Google Gemini API Key ([get it here](https://makersuite.google.com/app/apikey))

### Backend Setup

```bash
# 1. Navigate to backend
cd backend

# 2. Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure environment
cp .env.example .env
# Edit .env and add your API keys:
# RAZORPAY_KEY_ID=rzp_test_xxxxx
# RAZORPAY_KEY_SECRET=xxxxx
# GEMINI_API_KEY=xxxxx

# 5. Run the server
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# 6. In another terminal, seed the database
curl -X POST http://localhost:8000/api/seed?count=60
```

Backend will be running at `http://localhost:8000`  
API docs at `http://localhost:8000/docs`

### Frontend Setup

```bash
# 1. Navigate to frontend
cd frontend

# 2. Install dependencies
npm install

# 3. Run development server
npm run dev
```

Frontend will be running at `http://localhost:3000`

## 📖 Usage

### 1. View Dashboard
Navigate to `http://localhost:3000` to see:
- Total amount at risk
- Amount recovered
- Recovery rate percentage
- Recent transactions

### 2. Process Transactions
Click "Process" on any transaction to trigger the recovery pipeline:
- Agent diagnoses root cause using Gemini
- Decision engine evaluates policy rules
- Guardrails check for hard stops
- Action executor creates payment links or escalates

### 3. View Audit Trail
Click "View" on any transaction to see:
- Full transaction details
- All recovery actions taken
- Complete audit log with timestamps and reasoning

### 4. Live Feed
Navigate to `/feed` to see real-time transaction stream with auto-refresh

## 🎯 Demo Flow (for Pitch Video)

1. **Show Dashboard** — Point out the batch metrics (₹ at risk, recovered, rate)
2. **Seed Data** — Click "Seed Data" to populate 60 transactions
3. **Live Feed** — Show transactions across all 6 root causes
4. **Process Transaction** — Click into a failed payment, hit "Process"
5. **Show Decision Flow** — Highlight the diagnosis → decision → action sequence
6. **Show Guardrails** — Process a risk-flagged transaction (escalates, doesn't retry)
7. **Show Audit Trail** — Expand the audit log showing actor, event, reasoning
8. **Show Payment Link** — Display real Razorpay test-mode payment link created
9. **Mark Recovered** — Simulate success, show updated dashboard metrics

## 🔒 Guardrails

The system enforces strict safety rules:

| Guardrail | Behavior |
|---|---|
| Max Attempts | 3 recovery attempts max, then mark as exception |
| Cooldown | 6 hours between attempts (configurable) |
| Age Limit | Transactions > 7 days old are not recovered |
| Risk Flags | Velocity/fraud flags → escalate to human, never auto-retry |
| Opt-Out | Customer opt-out → hard stop all contact |
| Refund Issued | If refund processed → no recovery attempts |

## 📋 API Endpoints

| Endpoint | Method | Description |
|---|---|---|
| `/api/seed` | POST | Seed database with synthetic data |
| `/api/dashboard` | GET | Aggregate batch metrics |
| `/api/transactions` | GET | List transactions (paginated, filterable) |
| `/api/transactions/{id}` | GET | Transaction details + audit trail |
| `/api/transactions/{id}/process` | POST | Run recovery pipeline |
| `/api/transactions/{id}/mark-recovered` | PUT | Simulate payment success |
| `/api/policy-rules` | GET | List active policy rules |

## 🧪 Testing

### Test the Backend API

```bash
# Health check
curl http://localhost:8000/health

# Get dashboard metrics
curl http://localhost:8000/api/dashboard

# Process a specific transaction
curl -X POST http://localhost:8000/api/transactions/1/process

# Get transaction details with audit trail
curl http://localhost:8000/api/transactions/1
```

### Test Root Cause Classification

The seeder generates transactions across 6 root causes:
- 20% Insufficient funds
- 25% Auth failure (3DS/OTP)
- 15% Gateway timeout
- 20% Checkout abandonment
- 10% Risk flagged
- 10% Unknown

Process different transactions to see different recovery paths.

## 📁 Project Structure

```
/
├── backend/
│   ├── app/
│   │   ├── agent/           # Gemini diagnosis engine
│   │   ├── guardrails/      # Policy rules & guardrails
│   │   ├── executor/        # Action executor + Razorpay client
│   │   ├── api/             # FastAPI endpoints
│   │   ├── models/          # SQLAlchemy models
│   │   └── seed/            # Synthetic data generator
│   ├── requirements.txt
│   └── .env.example
│
├── frontend/
│   ├── pages/
│   │   ├── index.tsx        # Dashboard
│   │   ├── feed.tsx         # Live transaction feed
│   │   └── transactions/[id].tsx  # Transaction detail + audit trail
│   ├── lib/
│   │   └── api.ts           # API client
│   ├── styles/
│   │   └── globals.css      # Tailwind styles
│   └── package.json
│
└── docs/
    └── architecture.md      # Detailed architecture documentation
```

## 🎬 Video Demo Script

**Duration: 5 minutes**

1. **0:00-0:30** — The problem: Revenue leakage through failed payments
2. **0:30-1:15** — Architecture diagram: diagnose → decide → act → measure
3. **1:15-3:30** — Live demo:
   - Seed batch
   - Show live feed
   - Process 2-3 transactions (different root causes)
   - Show guardrail stopping a risky transaction
   - Show real payment link creation
4. **3:30-4:15** — Dashboard: recovery metrics, exceptions list
5. **4:15-5:00** — What makes this safe: LLM/rules split, audit trail, stopping rules

## 🚢 Deployment

### Backend (Railway/Render)
1. Create new project
2. Connect GitHub repo
3. Set environment variables (API keys)
4. Deploy from `/backend`

### Frontend (Vercel)
1. Import GitHub repo
2. Set build command: `cd frontend && npm run build`
3. Set `NEXT_PUBLIC_API_URL` to your backend URL
4. Deploy

## 🏆 What Makes This Buildathon-Ready

✅ **Measured money recovered** — Dashboard shows ₹ recovered / ₹ at risk / recovery rate %  
✅ **Compliant escalation** — Risk-flagged transactions go to humans, never auto-resolved  
✅ **Stopping rules** — Max attempts, cooldowns, age limits enforced by guardrails  
✅ **Audit trail** — Every decision logged with actor, event, reasoning, timestamp  
✅ **Real Razorpay integration** — Creates actual test-mode payment links  
✅ **Production-minded** — Fallback logic, error handling, deterministic rules  

## 📝 License

MIT License - Built for Razorpay AI Buildathon 2024

## 👥 Author

Built by your team for the Razorpay AI Buildathon 2024 — Track 03: AI Revenue Recovery

---

**Questions?** Check the [architecture documentation](./docs/architecture.md) for detailed system design.
