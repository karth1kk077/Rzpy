import asyncio
import datetime
import random
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.database import SessionLocal, init_db
from app.models.models import Transaction, PolicyRule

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
    "Kallesh Gowda", "Arjun Prasad", "Jyoti Mishra", "Karan Malhotra", "Riya Sen"
]

DOMAINS = ["gmail.com", "yahoo.com", "outlook.com", "hotmail.com"]

def generate_customer():
    name = random.choice(NAMES)
    first, last = name.lower().split()
    email = f"{first}.{last}@{random.choice(DOMAINS)}"
    # Generate 10-digit Indian mobile number starting with 6-9
    phone = f"+91{random.randint(6, 9)}{random.randint(10000000, 99999999)}"
    return name, email, phone

async def seed_data(count: int = 60):
    await init_db()
    async with SessionLocal() as session:
        # Check if already seeded to avoid duplicates
        from sqlalchemy import select, func
        result = await session.execute(select(func.count(Transaction.id)))
        existing_count = result.scalar()
        if existing_count > 0:
            print(f"Database already has {existing_count} transactions. Skipping seeding.")
            return

        print(f"Seeding {count} synthetic transactions...")

        # 1. Seed standard policy rules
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

        # 2. Seed Transactions
        now = datetime.datetime.now(datetime.timezone.utc)

        for i in range(count):
            name, email, phone = generate_customer()
            amount = float(random.choice([299.0, 499.0, 999.0, 1499.0, 2499.0, 4999.0, 9999.0]))

            # Distribute across causes
            rand = random.random()
            if rand < 0.20:
                root_cause = "insufficient_funds"
            elif rand < 0.45:
                root_cause = "auth_failure"
            elif rand < 0.60:
                root_cause = "gateway_timeout"
            elif rand < 0.80:
                root_cause = "checkout_abandonment"
            elif rand < 0.90:
                root_cause = "risk_flagged"
            else:
                root_cause = "unknown"

            # Select failure scenarios or set Cart Data for Checkout Abandonment
            failure_reason = None
            cart_data = None
            status = "failed"

            if root_cause == "checkout_abandonment":
                status = "abandoned"
                cart_data = {
                    "items": [
                        {"name": f"Premium Plan - {random.choice(['Monthly', 'Annual'])}", "quantity": 1, "price": amount}
                    ],
                    "checkout_step": random.choice(["contact_info_filled", "payment_selected"])
                }
            else:
                scenario = random.choice(FAILURE_SCENARIOS[root_cause])
                failure_reason = f"[{scenario['code']}] {scenario['message']}"

            # Distribute time values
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
                root_cause=None,  # We leave this NULL initially
                created_at=created_at,
                cart_data=cart_data,
                risk_flagged=risk_flag,
                opted_out=False,
                refund_issued=False
            )
            session.add(tx)

        await session.commit()
        print("Seeding completed successfully!")

if __name__ == "__main__":
    asyncio.run(seed_data())
