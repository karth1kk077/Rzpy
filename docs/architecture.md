# Payment Recovery Agent — Architecture Documentation

## System Overview

The Payment Recovery Agent is an AI-powered system that automatically recovers revenue from failed payments and abandoned checkouts on Razorpay's platform. It combines LLM-based diagnosis with deterministic rule enforcement to create an explainable, bounded, and gated recovery pipeline.

## Core Philosophy

**"LLM for judgment, rules for control"**

- **Gemini AI** handles ambiguous classification tasks (diagnosing failure reasons from error codes)
- **Deterministic rules** enforce all safety constraints (guardrails, stopping logic, attempt limits)
- This separation ensures we get AI's flexibility for pattern recognition while maintaining strict operational control

## Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                        FRONTEND (Next.js)                        │
│  ┌────────────┐  ┌───────────────┐  ┌──────────────────────┐   │
│  │ Dashboard   │  │ Live Feed      │  │ Transaction Detail   │   │
│  │ (metrics)   │  │ (real-time)    │  │ (audit trail)        │   │
│  └────────────┘  └───────────────┘  └──────────────────────┘   │
└───────────────────────────┬───────────────────────────────────┘
                             │ REST API (HTTP/JSON)
┌───────────────────────────▼───────────────────────────────────┐
│                    BACKEND (FastAPI)                            │
│  ┌──────────────┐   ┌───────────────┐   ┌───────────────────┐ │
│  │ API Endpoints │→ │ Agent Engine   │→ │ Action Executor    │ │
│  │               │   │ (Diagnosis)    │   │                    │ │
│  └──────────────┘   └───────┬───────┘   └──────────┬─────────┘ │
│                              │                       │            │
│                     ┌────────▼───────────────────────▼─────┐    │
│                     │  Guardrail & Policy Engine            │    │
│                     │  (Max attempts, cooldown, hard stops) │    │
│                     └────────────────┬───────────────────────┘   │
└──────────────────────────────────────┼──────────────────────────┘
                                        │
                       ┌────────────────▼─────────────────┐
                       │  Razorpay Test-Mode APIs          │
                       │  - Payment Links API               │
                       │  - Orders API                      │
                       └──────────────────────────────────────┘
                                        │
                       ┌────────────────▼─────────────────┐
                       │  SQLite Database                   │
                       │  - transactions                    │
                       │  - actions                         │
                       │  - audit_log (append-only)         │
                       │  - policy_rules                    │
                       └──────────────────────────────────────┘
```

## Data Flow: Recovery Pipeline

### Step 1: INGEST
```
Failed Payment Event
  ↓
API Endpoint: POST /api/ingest
  ↓
Create Transaction record
  ↓
Log audit entry: "webhook_payment.failed_received"
```

### Step 2: DIAGNOSE
```
Transaction (status, failure_reason, amount)
  ↓
Agent Engine (diagnosis.py)
  ├─→ Try Gemini API classification
  │   └─→ Structured output: {root_cause, confidence, reason}
  └─→ Fallback to rule-based classifier if API unavailable
  ↓
Update Transaction.root_cause
  ↓
Log audit entry: "diagnosed" with {root_cause, confidence, reason}
```

**Root Cause Taxonomy:**
1. `insufficient_funds` — Bank decline due to low balance
2. `auth_failure` — 3DS/OTP timeout or incorrect credentials
3. `gateway_timeout` — Network failure or bank gateway down
4. `checkout_abandonment` — Cart created but payment not attempted
5. `risk_flagged` — Velocity limits, fraud flags, suspicious patterns
6. `unknown` — Unclassifiable errors

### Step 3: DECIDE
```
Transaction + root_cause
  ↓
Guardrail Check (policy_engine.py)
  ├─→ Check opted_out → BLOCK
  ├─→ Check refund_issued → BLOCK
  ├─→ Check risk_flagged → ESCALATE
  ├─→ Check age > 7 days → BLOCK
  ├─→ Check attempts >= 3 → BLOCK
  └─→ Check cooldown < 6h → BLOCK
  ↓
If guardrails pass:
  ↓
Query Policy Rules (priority order)
  ├─→ Match root_cause
  └─→ Match max_attempts condition
  ↓
Return Decision: {action_type, reasoning, attempt_number}
  ↓
Log audit entry: "decision_made" with {rule_name, decision}
```

**Policy Rules (seeded by default):**

| Priority | Rule | Condition | Action |
|---|---|---|---|
| 1 | Bank Timeout Auto-Retry | gateway_timeout, attempt ≤ 1 | retry |
| 2 | Insufficient Funds Nudge | insufficient_funds, attempt ≤ 2 | nudge |
| 3 | 3DS Failure Payment Link | auth_failure | payment_link |
| 4 | Escalate Velocity & Risk | risk_flagged | escalate |
| 5 | Checkout Abandonment Nudge | checkout_abandonment | nudge |
| 100 | Fallback Escalation | unknown | escalate |

### Step 4: ACT
```
Decision {action_type, reasoning}
  ↓
Action Executor (actions.py)
  ↓
┌─────────────────────────────────────┐
│ action_type = "payment_link"        │
│   ↓                                 │
│ Call Razorpay Client                │
│   client.payment_link.create({      │
│     amount: INR in paise,           │
│     customer: {email, phone},       │
│     notify: {sms: false}            │
│   })                                │
│   ↓                                 │
│ Store link_id, link_url in Action  │
│   ↓                                 │
│ Log audit: "payment_link_created"  │
└─────────────────────────────────────┘
┌─────────────────────────────────────┐
│ action_type = "retry"               │
│   ↓                                 │
│ Simulate payment retry              │
│   ↓                                 │
│ Log audit: "retry_attempted"       │
└─────────────────────────────────────┘
┌─────────────────────────────────────┐
│ action_type = "nudge"               │
│   ↓                                 │
│ Generate reminder message           │
│   ↓                                 │
│ Log audit: "nudge_sent" (simulated)│
└─────────────────────────────────────┘
┌─────────────────────────────────────┐
│ action_type = "escalate"            │
│   ↓                                 │
│ Mark transaction.status = exception│
│   ↓                                 │
│ Log audit: "escalated_to_human"    │
└─────────────────────────────────────┘
  ↓
Update Transaction.last_action_at
  ↓
Create Action record with result_data
```

### Step 5: MEASURE
```
Dashboard API: GET /api/dashboard
  ↓
Aggregate queries:
  ├─→ SUM(amount) WHERE status IN ('failed','abandoned','recovered','exception')
  ├─→ SUM(amount) WHERE status = 'recovered'
  ├─→ COUNT(*) GROUP BY root_cause
  └─→ SELECT * WHERE status = 'exception' LIMIT 5
  ↓
Return:
  {
    total_at_risk: ₹X,
    recovered_amount: ₹Y,
    recovery_rate_pct: (Y/X)*100,
    exception_count: N,
    by_root_cause: [...]
  }
```

## Database Schema

### transactions
| Column | Type | Description |
|---|---|---|
| id | INTEGER PK | Auto-increment |
| razorpay_order_id | STRING UNIQUE | Razorpay order identifier |
| razorpay_payment_id | STRING | Razorpay payment identifier |
| amount | FLOAT | Transaction amount in INR |
| currency | STRING | Default "INR" |
| customer_id | STRING | Customer identifier |
| customer_email | STRING | Customer email |
| customer_phone | STRING | Customer phone |
| status | STRING | created \| failed \| abandoned \| recovered \| exception |
| failure_reason | TEXT | Raw error code + message |
| root_cause | STRING | Classified bucket (6 options) |
| created_at | DATETIME | Timestamp |
| last_action_at | DATETIME | Last recovery attempt |
| cart_data | JSON | For abandoned checkouts |
| risk_flagged | BOOLEAN | Security/velocity flag |
| opted_out | BOOLEAN | Customer opt-out |
| refund_issued | BOOLEAN | Refund processed |

### actions
| Column | Type | Description |
|---|---|---|
| id | INTEGER PK | Auto-increment |
| transaction_id | INTEGER FK | References transactions.id |
| action_type | STRING | retry \| payment_link \| nudge \| escalate \| none |
| reasoning | TEXT | Why agent chose this (logged) |
| attempt_number | INTEGER | 1, 2, or 3 |
| status | STRING | pending \| sent \| succeeded \| failed |
| result_data | JSON | API response, link URL, etc. |
| created_at | DATETIME | When decision made |
| executed_at | DATETIME | When action ran |
| razorpay_link_id | STRING | Payment link ID |
| razorpay_link_url | STRING | Payment link short URL |

### audit_log (append-only)
| Column | Type | Description |
|---|---|---|
| id | INTEGER PK | Auto-increment |
| transaction_id | INTEGER FK | References transactions.id |
| actor | STRING | agent \| system \| guardrail \| user |
| event | STRING | Event type (diagnosed, decision_made, etc.) |
| detail_json | JSON | Full event details |
| created_at | DATETIME | Timestamp |

### policy_rules
| Column | Type | Description |
|---|---|---|
| id | INTEGER PK | Auto-increment |
| name | STRING UNIQUE | Rule identifier |
| description | TEXT | Human-readable explanation |
| condition_json | JSON | Match conditions |
| action_json | JSON | Action to take |
| active | BOOLEAN | Enable/disable |
| priority | INTEGER | Lower = higher priority |
| created_at | DATETIME | Timestamp |
| updated_at | DATETIME | Last modified |

## Guardrail Implementation

**File:** `backend/app/guardrails/policy_engine.py`

### Guardrail Checks (in order)
1. **Opt-out** — `if transaction.opted_out: return BLOCK`
2. **Refund issued** — `if transaction.refund_issued: return BLOCK`
3. **Already recovered** — `if transaction.status == 'recovered': return BLOCK`
4. **Risk flagged** — `if transaction.risk_flagged: return ESCALATE`
5. **Age limit** — `if (now - transaction.created_at).days > 7: return BLOCK`
6. **Max attempts** — `if len(actions) >= 3: return BLOCK`
7. **Cooldown** — `if (now - last_action.created_at).hours < 6: return BLOCK`

If all pass → Proceed to policy rules matching

### GuardrailVerdict
```python
class GuardrailVerdict:
    allowed: bool
    reason: str
    category: str  # "allowed" | "blocked" | "escalate"
```

## Agent Design: Diagnosis Step

**File:** `backend/app/agent/diagnosis.py`

### Gemini Integration
```python
model = genai.GenerativeModel('gemini-1.5-flash')
response = model.generate_content(
    prompt,
    generation_config=genai.GenerationConfig(
        response_mime_type="application/json",
        response_schema=DiagnosisResponse
    )
)
```

### Structured Output (Pydantic)
```python
class DiagnosisResponse(BaseModel):
    root_cause: str  # One of 6 buckets
    confidence: float  # 0.0 to 1.0
    reason: str  # One-sentence explanation
```

### Fallback Logic
If Gemini API fails or is unconfigured:
- Falls back to deterministic keyword matching
- Checks failure_reason text for signals:
  - "insufficient" / "balance" → insufficient_funds
  - "otp" / "3ds" / "timeout" → auth_failure (if not gateway)
  - "gateway" / "timeout" / "network" → gateway_timeout
  - "velocity" / "fraud" / "blocked" → risk_flagged
  - No match → unknown

## Action Executor: Payment Link Flow

**File:** `backend/app/executor/razorpay_client.py`

### Real Razorpay Integration
```python
client = razorpay.Client(auth=(key_id, key_secret))
response = client.payment_link.create({
    "amount": int(amount * 100),  # Convert INR to paise
    "currency": "INR",
    "accept_partial": False,
    "description": f"Payment Recovery - Order {order_id}",
    "customer": {
        "name": customer_name,
        "email": customer_email,
        "contact": customer_phone
    },
    "notify": {"sms": False, "email": False},  # Disabled in test mode
    "reminder_enable": False
})
```

### Mock Fallback
If API keys not configured:
```python
return {
    "success": True,
    "id": f"pl_mock_{uuid}",
    "short_url": f"https://rzp.io/i/mock_{uuid}",
    "is_simulated": True
}
```

## Frontend Architecture

### Technology Choices
- **Next.js 14** — Pages Router for simplicity
- **TypeScript** — Type safety for API contracts
- **Tailwind CSS** — Utility-first styling
- **SWR / axios** — Data fetching with auto-refresh
- **No state management library** — Simple useState/useEffect sufficient

### Pages
1. **Dashboard (`/`)** — Metrics cards + recent transactions table
2. **Live Feed (`/feed`)** — Auto-refreshing transaction list with filters
3. **Transaction Detail (`/transactions/[id]`)** — Full audit trail + action buttons

### API Client Pattern
```typescript
// lib/api.ts
export const api = axios.create({
  baseURL: process.env.NEXT_PUBLIC_API_URL || 'http://127.0.0.1:8000'
})

export const getTransactions = (params) => api.get('/api/transactions', { params })
export const processTransaction = (id) => api.post(`/api/transactions/${id}/process`)
```

## Security Considerations

### What This System Does NOT Do
- Never moves money automatically (only creates payment links)
- Never retries risk-flagged transactions
- Never contacts opted-out customers
- Never exceeds attempt limits
- Never bypasses cooldown periods

### Audit Trail Guarantees
- Every decision logged before execution
- Logs are append-only (never mutated)
- Actor field identifies who made the decision (agent | system | guardrail | user)
- Timestamps in UTC
- Full reasoning text stored

### API Key Safety
- FastAPI checks a bearer token on every `/api` request
- Viewer tokens allow reads. Operator tokens also allow seeding and recovery actions.
- Quick start scripts bind to loopback. Hosted clients connect over HTTPS from configured frontend origins.
- Keys stored in `.env` (gitignored)
- Missing provider keys enable mock mode
- Use Razorpay test mode keys

## Performance Characteristics

### Database Queries
- Dashboard metrics: 3 aggregate queries (cacheable)
- Transaction list: 1 query + N attempt counts (paginated)
- Transaction detail: 3 queries (transaction, actions, audit_log)

### Optimization Opportunities
1. Add Redis for dashboard caching
2. Batch attempt counts in transaction list query
3. Use WebSocket for live feed instead of polling
4. Add database indexes on `status`, `root_cause`, `created_at`

## Deployment Architecture

### Backend (Railway/Render)
```yaml
Environment:
  PYTHON_VERSION: 3.11
  RAZORPAY_KEY_ID: ${{ secrets.RAZORPAY_KEY_ID }}
  RAZORPAY_KEY_SECRET: ${{ secrets.RAZORPAY_KEY_SECRET }}
  GEMINI_API_KEY: ${{ secrets.GEMINI_API_KEY }}
  API_OPERATOR_TOKEN: ${{ secrets.API_OPERATOR_TOKEN }}
  API_VIEWER_TOKEN: ${{ secrets.API_VIEWER_TOKEN }}
  API_ALLOWED_ORIGINS: '["https://your-frontend.vercel.app"]'
  DATABASE_URL: sqlite+aiosqlite:///./payment_recovery.db

Build:
  - pip install -r backend/requirements.txt

Start:
  - uvicorn app.main:app --host 0.0.0.0 --port $PORT
```

### Frontend (Vercel)
```yaml
Environment:
  NEXT_PUBLIC_API_URL: https://your-backend.railway.app

Build:
  - cd frontend && npm run build

Output:
  - frontend/.next
```

## Testing Strategy

### Manual Testing Checklist
- [ ] Seed 60 transactions
- [ ] Verify all 6 root causes are classified
- [ ] Process insufficient_funds → nudge sent
- [ ] Process auth_failure → payment link created
- [ ] Process gateway_timeout → retry executed
- [ ] Process risk_flagged → escalated (not retried)
- [ ] Process checkout_abandonment → nudge sent
- [ ] Verify max 3 attempts enforced
- [ ] Verify cooldown blocks immediate retry
- [ ] Verify audit log shows all events
- [ ] Verify dashboard metrics update correctly

### Automated Testing (Future)
```python
# tests/test_guardrails.py
def test_max_attempts_enforced():
    # Create transaction with 3 existing actions
    # Attempt to process again
    # Assert decision is "none" and reasoning mentions max attempts

def test_risk_flagged_escalates():
    # Create transaction with risk_flagged=True
    # Attempt to process
    # Assert action_type is "escalate"
```

## Future Enhancements

### Phase 2 (Post-Buildathon)
1. **Multi-merchant support** — Separate API keys per merchant
2. **Subscription recovery** — Handle recurring payment failures
3. **B2B receivables** — Invoice payment recovery
4. **Hinglish voice nudges** — WhatsApp audio messages
5. **A/B testing framework** — Compare nudge copy variants
6. **ML model for success prediction** — Predict which recovery path works best

### Production Readiness
1. Replace SQLite with PostgreSQL
2. Add Alembic for database migrations
3. Implement proper authentication/authorization
4. Add rate limiting on API endpoints
5. Set up monitoring (Sentry, DataDog)
6. Add comprehensive test suite
7. Implement circuit breakers for external APIs
8. Add webhook signature verification

## Key Design Decisions & Rationale

### Why SQLite?
- Zero setup for demo/development
- Async support via aiosqlite
- Easy to upgrade to Postgres later
- Single-file database is portable

### Why Gemini over GPT-4?
- Free tier sufficient for buildathon
- Structured output natively supported
- Fast inference (gemini-1.5-flash)
- Easy fallback to rules if unavailable

### Why FastAPI over Flask?
- Native async/await support
- Automatic OpenAPI docs
- Type hints with Pydantic
- Modern Python best practices

### Why Next.js over React SPA?
- Built-in routing
- API routes option (not used, but available)
- Optimized production builds
- Vercel deployment integration

### Why No WebSockets?
- Polling every 5s is sufficient for demo
- Simpler to implement and debug
- WebSockets add deployment complexity
- Can upgrade later if needed

## Conclusion

This architecture achieves the buildathon's core requirements:

✅ **Measured recovery** — Dashboard shows hard numbers  
✅ **Compliant escalation** — Risk-flagged transactions go to humans  
✅ **Stopping rules** — Guardrails enforce all limits  
✅ **Audit trail** — Every decision is logged and explainable  

The system is production-minded (fallbacks, error handling, deterministic rules) while remaining demo-friendly (mock modes, synthetic data, simple deployment).

**Total build time:** ~1-2 weeks for a solo/small team  
**Demo time:** 5 minutes to show the full pipeline  
**Deployment time:** <30 minutes to production  

---

*Built for Razorpay AI Buildathon 2024 — Track 03: AI Revenue Recovery*
