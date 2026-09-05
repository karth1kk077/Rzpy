import asyncio
import datetime
import random
from sqlalchemy import delete, select, func
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.database import SessionLocal, init_db
from app.models.models import Transaction, Action, AuditLog, PolicyRule

# Seed parameters for root causes
FAILURE_SCENARIOS = {
    "insufficient_funds": [
        {"code": "BAD_REQUEST_INSUFFICIENT_FUNDS", "message": "Failure bank responded insufficient funds in card details"},
        {"code": "INSUFFICIENT_FUNDS", "message": "The transaction was declined due to insufficient funds in the account."},
        {"code": "BAD_REQUEST_LOW_BALANCE", "message": "Your card has insufficient funds for this transaction. Please use another card."}
    ],
    "auth_failure": [
        {"code": "BAD_REQUEST_PAYMENT_TIMED_OUT", "message": "Payment failed: 3DS Authentication Timeout or user canceled otp page"},
        {"code": "3DS_AUTH_FAILED", "message": "3D Secure authentication failed. Incorrect OTP entered by customer."},
        {"code": "BAD_REQUEST_PAYMENT_OTP_INCORRECT", "message": "OTP verification failed. Please try again with the correct OTP."}
    ],
    "gateway_timeout": [
        {"code": "GATEWAY_ERROR", "message": "The bank gateway took too long to respond. Network drop-off."},
        {"code": "GATEWAY_TIMEOUT", "message": "Downstream partner bank is currently experiencing high latency. Connection reset."},
        {"code": "BAD_REQUEST_GATEWAY_DOWN", "message": "Bank gateway is temporarily down. Please try again later."}
    ],
    "risk_flagged": [
        {"code": "VELOCITY_LIMIT_EXCEEDED", "message": "Transaction blocked: High frequency payment attempts detected on this card (Velocity Flag)."},
        {"code": "RISK_SUSPICIOUS_CARD", "message": "Blocked by fraud detection system: Card blocklisted. Suspicious billing pattern."},
        {"code": "BAD_REQUEST_CARD_VELOCITY", "message": "Velocity check failed. Too many OTP attempts from this IP address."}
    ],
    "unknown": [
        {"code": "INTERNAL_SERVER_ERROR", "message": "An unclassified database error occurred inside the gateway system."},
        {"code": "UNKNOWN_ERROR", "message": "An unknown error has occurred in the card tokenization processing pipeline."},
        {"code": "BAD_REQUEST_INVALID_EXPIRY", "message": "The card expiry date format was invalid."}
    ]
}

NAMES = [
    "Rahul Sharma", "Priya Patel", "Amit Singh", "Sneha Reddy", "Vikram Joshi",
    "Ananya Sen", "Rohan Gupta", "Deepika Iyer", "Sanjay Verma", "Meera Nair",
    "Kallesh Gowda", "Arjun Prasad", "Jyoti Mishra", "Karan Malhotra", "Riya Sen",
    "Aditya Kulkarni", "Pooja Deshmukh", "Nikhil Rao", "Farah Khan", "Harsh Vardhan",
    "Kavya Krishnan", "Suresh Menon", "Tara Bhattacharya", "Dev Patel", "Ishita Bose", "Sameer Kapoor"
]

DOMAINS = ["gmail.com", "yahoo.com", "outlook.com", "hotmail.com"]

# Curated product catalog used for cart data (abandoned checkouts) and order descriptions
PRODUCTS = [
    "Premium Plan", "Enterprise Plan", "Cloud Storage Add-on", "Annual Subscription",
    "E-commerce Order", "Software License", "Consulting Retainer", "Course Bundle",
    "Hardware Accessory", "Design Service"
]

# Curated ticket sizes weighted toward mid/high-value orders so dashboard
# aggregates (total at risk, recovered) look substantial.
AMOUNT_OPTIONS = [
    (299, 1), (499, 1), (999, 2), (1499, 2), (2499, 3),
    (4999, 3), (9999, 3), (14999, 2), (19999, 1)
]

# Curated root-cause distribution for a realistic recovery pipeline mix
CAUSE_OPTIONS = [
    ("insufficient_funds", 24),
    ("auth_failure", 22),
    ("gateway_timeout", 16),
    ("checkout_abandonment", 22),
    ("risk_flagged", 10),
    ("unknown", 6)
]


def generate_customer():
    name = random.choice(NAMES)
    first, last = name.lower().split()
    email = f"{first}.{last}@{random.choice(DOMAINS)}"
    # Generate 10-digit Indian mobile number starting with 6-9
    phone = f"+91{random.randint(6, 9)}{random.randint(10000000, 99999999)}"
    return name, email, phone


def pick_amount():
    amounts, weights = zip(*AMOUNT_OPTIONS)
    return float(random.choices(amounts, weights=weights, k=1)[0])


async def seed_data(count: int = 70):
    """
    Seed the database with a fresh, curated batch of synthetic transactions.

    Replaces any existing rows (audit logs, actions, transactions and policy
    rules are wiped first) so re-seeding always produces exactly `count`
    transactions. Previously the seeder silently returned whenever the
    database was non-empty, which left stale handfuls of rows behind.

    A small slice of the batch is deliberately crafted to trigger specific
    guardrail stopping rules on camera:
      - opt-out          -> ``opted_out=True`` (blocked: customer opted out)
      - refund issued    -> ``refund_issued=True`` (blocked: refund processed)
      - stale            -> created_at older than the 7-day age limit
    """
    await init_db()
    async with SessionLocal() as session:
        # 1. Clear any existing recovery data so the batch is a clean slate.
        #    Delete children (audit logs, actions) before transactions due to FKs.
        await session.execute(delete(AuditLog))
        await session.execute(delete(Action))
        await session.execute(delete(Transaction))
        await session.execute(delete(PolicyRule))
        await session.commit()

        print(f"Seeding {count} synthetic transactions (replacing existing data)...")

        # 2. Seed standard policy rules
        default_rules = [
            PolicyRule(
                name="Bank Timeout Auto-Retry",
                description="Immediately retry gateway timeouts once within 5 minutes.",
                condition_json={"root_cause": "gateway_timeout", "max_attempts": 1},
                action_json={"action_type": "retry", "reason": "Deterministic rule: Bank/gateway timeout detected. Retrying immediately."},
                active=True,
                priority=1
            ),
            PolicyRule(
                name="Insufficient Funds Nudge",
                description="Wait for 1 day, then nudge the customer via simulated message.",
                condition_json={"root_cause": "insufficient_funds", "max_attempts": 2},
                action_json={"action_type": "nudge", "reason": "Deterministic rule: Insufficient funds. Schedule reminder after cooldown."},
                active=True,
                priority=2
            ),
            PolicyRule(
                name="3DS Failure Payment Link",
                description="Upon OTP/3DS failure, issue a new Razorpay payment link via customer SMS/Email.",
                condition_json={"root_cause": "auth_failure"},
                action_json={"action_type": "payment_link", "reason": "Deterministic rule: Auth failure. Issuing replacement payment link."},
                active=True,
                priority=3
            ),
            PolicyRule(
                name="Escalate Velocity & High Risk",
                description="Never auto-recover velocity or risk-flagged transactions. Hand off to manual finance desk.",
                condition_json={"root_cause": "risk_flagged"},
                action_json={"action_type": "escalate", "reason": "Deterministic rule: High-risk pattern or security flag. Transfer to human verification."},
                active=True,
                priority=4
            ),
            PolicyRule(
                name="Checkout Abandonment Nudge",
                description="Send a reminder link containing cart info 15 minutes after checkout is abandoned.",
                condition_json={"root_cause": "checkout_abandonment"},
                action_json={"action_type": "nudge", "reason": "Deterministic rule: Checkout abandoned with no payment attempt. Sending nudge with redirect link."},
                active=True,
                priority=5
            ),
            PolicyRule(
                name="Fallback Escalation",
                description="Escalate unknown or unclassified root causes directly to humans.",
                condition_json={"root_cause": "unknown"},
                action_json={"action_type": "escalate", "reason": "Deterministic rule: Unknown root cause. Escalate to engineering operations."},
                active=True,
                priority=100
            )
        ]

        for rule in default_rules:
            session.add(rule)

        # 3. Seed curated transactions
        now = datetime.datetime.now(datetime.timezone.utc)

        # A curated slice reserved for guardrail demonstration rows.
        # Each of these triggers a different hard stop when "Process" is clicked.
        n_opted_out = min(3, count)
        n_refund_issued = min(3, max(0, count - n_opted_out))
        n_stale = min(4, max(0, count - n_opted_out - n_refund_issued))

        # Pre-sample the cause sequence so the batch follows the curated distribution
        causes, weights = zip(*CAUSE_OPTIONS)
        seed_causes = random.choices(causes, weights=weights, k=count)

        for i in range(count):
            name, email, phone = generate_customer()
            amount = pick_amount()
            product = random.choice(PRODUCTS)
            root_cause = seed_causes[i]

            # Guardrail demonstration flags assigned to the reserved slice
            opted_out = i < n_opted_out
            refund_issued = n_opted_out <= i < n_opted_out + n_refund_issued
            stale = n_opted_out + n_refund_issued <= i < n_opted_out + n_refund_issued + n_stale

            # Select failure scenarios or set Cart Data for Checkout Abandonment
            failure_reason = None
            cart_data = None
            status = "failed"

            if root_cause == "checkout_abandonment":
                status = "abandoned"
                cart_data = {
                    "items": [
                        {"name": product, "quantity": 1, "price": amount}
                    ],
                    "checkout_step": random.choice(["contact_info_filled", "payment_selected"])
                }
            else:
                scenario = random.choice(FAILURE_SCENARIOS[root_cause])
                failure_reason = f"[{scenario['code']}] {scenario['message']}"

            # Distribute time values: stale rows fall outside the 7-day recovery
            # window so the age guardrail blocks them; everything else is fresh.
            if stale:
                time_delta = datetime.timedelta(days=random.randint(9, 14))
            else:
                time_delta = random.choice([
                    datetime.timedelta(days=random.randint(1, 5)),
                    datetime.timedelta(hours=random.randint(1, 23)),
                    datetime.timedelta(minutes=random.randint(5, 59))
                ])
            created_at = now - time_delta

            # Simulate Razorpay transaction ID structure
            rz_order_id = f"order_{''.join(random.choices('abcdefghijklmnopqrstuvwxyz0123456789', k=14))}"
            rz_payment_id = None if status == "abandoned" else f"pay_{''.join(random.choices('abcdefghijklmnopqrstuvwxyz0123456789', k=14))}"

            # Determine initial risk flags
            risk_flag = (root_cause == "risk_flagged")

            tx = Transaction(
                razorpay_order_id=rz_order_id,
                razorpay_payment_id=rz_payment_id,
                amount=amount,
                currency="INR",
                customer_id=f"cust_{''.join(random.choices('abcdefghijklmnopqrstuvwxyz0123456789', k=14))}",
                customer_email=email,
                customer_phone=phone,
                status=status,
                failure_reason=failure_reason,
                root_cause=None,  # We leave this NULL initially - diagnosed on first Process click
                created_at=created_at,
                cart_data=cart_data,
                risk_flagged=risk_flag,
                opted_out=opted_out,
                refund_issued=refund_issued
            )
            session.add(tx)

        await session.commit()
        print(f"Seeding completed successfully: {count} transactions across 6 root causes.")
        print(f"Guardrail demo rows: {n_opted_out} opted-out, {n_refund_issued} refund-issued, {n_stale} stale (>7 days).")
        result = await session.execute(select(func.count(Transaction.id)))
        print(f"Database now contains {result.scalar()} transactions.")


if __name__ == "__main__":
    asyncio.run(seed_data())