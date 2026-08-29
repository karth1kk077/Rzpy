import logging
import datetime
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.models import Transaction, Action, PolicyRule, AuditLog
from app.config import settings

logger = logging.getLogger(__name__)

async def log_audit(db: AsyncSession, transaction_id: int, actor: str, event: str, details: dict):
    """Utility to write an entry to the append-only audit path."""
    audit = AuditLog(
        transaction_id=transaction_id,
        actor=actor,
        event=event,
        detail_json=details
    )
    db.add(audit)
    await db.commit()

class GuardrailVerdict:
    def __init__(self, allowed: bool, reason: str, category: str = "allowed"):
        self.allowed = allowed
        self.reason = reason
        self.category = category

async def check_guardrails(db: AsyncSession, transaction: Transaction) -> GuardrailVerdict:
    """Apply strict guardrail rules."""
    if transaction.opted_out:
        return GuardrailVerdict(False, "Customer has opted out of communication channels.", "blocked")
    if transaction.refund_issued:
        return GuardrailVerdict(False, "A refund was already processed for this transaction.", "blocked")
    if transaction.status == "recovered":
        return GuardrailVerdict(False, "Transaction state is already 'recovered'. No action needed.", "blocked")
    if transaction.risk_flagged:
        return GuardrailVerdict(False, "High risk score detected. Handing off to manual operations.", "escalate")

    now = datetime.datetime.now(datetime.timezone.utc)
    if transaction.created_at:
        tx_created = transaction.created_at
        if tx_created.tzinfo is None:
            tx_created = tx_created.replace(tzinfo=datetime.timezone.utc)
        age = now - tx_created
        if age.days > settings.MAX_TRANSACTION_AGE_DAYS:
            return GuardrailVerdict(False, f"Transaction is stale ({age.days} days old).", "blocked")

    result = await db.execute(
        select(Action).where(Action.transaction_id == transaction.id).order_by(Action.created_at.desc())
    )
    actions = result.scalars().all()
    attempts_count = len(actions)

    if attempts_count >= settings.MAX_RECOVERY_ATTEMPTS:
        return GuardrailVerdict(False, f"Reached maximum recovery attempt limit ({attempts_count}).", "blocked")

    if attempts_count > 0:
        last_action = actions[0]
        last_action_time = last_action.created_at
        if last_action_time.tzinfo is None:
            last_action_time = last_action_time.replace(tzinfo=datetime.timezone.utc)
        elapsed = now - last_action_time
        elapsed_hours = elapsed.total_seconds() / 3600.0
        if elapsed_hours < settings.COOLDOWN_HOURS:
            return GuardrailVerdict(False, f"Cooldown active. Last action {elapsed_hours:.1f}h ago.", "blocked")

    return GuardrailVerdict(True, "All guardrails cleared. Action permitted.")

async def evaluate_decision(db: AsyncSession, transaction: Transaction) -> dict:
    """Evaluates policy rules and guardrails, returns the action decision."""
    verdict = await check_guardrails(db, transaction)

    result = await db.execute(select(Action).where(Action.transaction_id == transaction.id))
    actions = result.scalars().all()
    next_attempt = len(actions) + 1

    if not verdict.allowed:
        if verdict.category == "escalate":
            await log_audit(db, transaction.id, "guardrail", "escalated", {"reason": verdict.reason})
            return {
                "action_type": "escalate",
                "reasoning": f"Guardrail Escalated: {verdict.reason}",
                "attempt_number": next_attempt,
                "status": "pending"
            }
        else:
            await log_audit(db, transaction.id, "guardrail", "blocked", {"reason": verdict.reason})
            return {
                "action_type": "none",
                "reasoning": f"Guardrail Blocked: {verdict.reason}",
                "attempt_number": next_attempt,
                "status": "none"
            }

    stmt = select(PolicyRule).where(PolicyRule.active == True).order_by(PolicyRule.priority.asc())
    rules = (await db.execute(stmt)).scalars().all()

    matched_rule = None
    for rule in rules:
        cond = rule.condition_json
        if "root_cause" in cond and cond["root_cause"] != transaction.root_cause:
            continue
        if "max_attempts" in cond and next_attempt > cond["max_attempts"]:
            continue
        matched_rule = rule
        break

    if matched_rule:
        action_data = matched_rule.action_json
        decision = {
            "action_type": action_data.get("action_type"),
            "reasoning": f"Policy Rule '{matched_rule.name}': {action_data.get('reason')}",
            "attempt_number": next_attempt,
            "status": "pending"
        }
        await log_audit(db, transaction.id, "agent", "decision_made", {
            "rule_name": matched_rule.name,
            "decision": decision
        })
        return decision

    decision = {
        "action_type": "escalate" if transaction.root_cause == "unknown" else "nudge",
        "reasoning": "Fallback default: No explicit policy rule matched.",
        "attempt_number": next_attempt,
        "status": "pending"
    }
    await log_audit(db, transaction.id, "agent", "decision_made", {
        "rule_name": "Default Fallback",
        "decision": decision
    })
    return decision
