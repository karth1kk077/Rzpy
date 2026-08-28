from sqlalchemy import Column, Integer, String, Float, DateTime, JSON, ForeignKey, Text, Boolean
from sqlalchemy.sql import func
from app.models.database import Base

class Transaction(Base):
    __tablename__ = "transactions"

    id = Column(Integer, primary_key=True, index=True)
    razorpay_order_id = Column(String, unique=True, index=True, nullable=True)
    razorpay_payment_id = Column(String, unique=True, index=True, nullable=True)
    amount = Column(Float, nullable=False)
    currency = Column(String, default="INR")
    customer_id = Column(String, index=True)
    customer_email = Column(String)
    customer_phone = Column(String)

    # Status tracking
    status = Column(String, default="created")  # created | failed | abandoned | recovered | exception
    failure_reason = Column(Text, nullable=True)  # Raw gateway/bank code
    root_cause = Column(String, nullable=True)  # Classified bucket

    # Metadata
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    last_action_at = Column(DateTime(timezone=True), nullable=True)

    # Additional fields
    cart_data = Column(JSON, nullable=True)  # For abandoned checkouts
    risk_flagged = Column(Boolean, default=False)
    opted_out = Column(Boolean, default=False)
    refund_issued = Column(Boolean, default=False)

class Action(Base):
    __tablename__ = "actions"

    id = Column(Integer, primary_key=True, index=True)
    transaction_id = Column(Integer, ForeignKey("transactions.id"), nullable=False, index=True)

    # Action details
    action_type = Column(String, nullable=False)  # retry | payment_link | nudge | escalate | none
    reasoning = Column(Text, nullable=False)  # Why the agent chose this
    attempt_number = Column(Integer, default=1)

    # Status tracking
    status = Column(String, default="pending")  # pending | sent | succeeded | failed
    result_data = Column(JSON, nullable=True)  # API response, link created, etc.

    # Timing
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    executed_at = Column(DateTime(timezone=True), nullable=True)

    # Razorpay specific (for payment links)
    razorpay_link_id = Column(String, nullable=True)
    razorpay_link_url = Column(String, nullable=True)

class AuditLog(Base):
    __tablename__ = "audit_log"

    id = Column(Integer, primary_key=True, index=True)
    transaction_id = Column(Integer, ForeignKey("transactions.id"), nullable=True, index=True)

    # Event tracking
    actor = Column(String, nullable=False)  # 'agent' | 'system' | 'guardrail' | 'user'
    event = Column(String, nullable=False)  # Event type
    detail_json = Column(JSON, nullable=True)  # Full event details

    # Timing
    created_at = Column(DateTime(timezone=True), server_default=func.now())

class PolicyRule(Base):
    __tablename__ = "policy_rules"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, nullable=False)
    description = Column(Text, nullable=True)

    # Rule definition
    condition_json = Column(JSON, nullable=False)  # Match conditions
    action_json = Column(JSON, nullable=False)  # Action to take

    # Status
    active = Column(Boolean, default=True)
    priority = Column(Integer, default=100)  # Lower = higher priority

    # Timing
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
