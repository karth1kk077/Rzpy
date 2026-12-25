from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, desc, case
from app.api.auth import Role, authorize
from app.models.database import get_db
from app.models.models import Transaction, Action, AuditLog, PolicyRule
from app.agent.diagnosis import diagnose_transaction
from app.guardrails.policy_engine import evaluate_decision, log_audit
from app.executor.actions import execute_action
from app.seed.synthetic_data import seed_data

router = APIRouter(prefix="/api", dependencies=[Depends(authorize)])


@router.get("/session")
async def get_session(role: Role = Depends(authorize)):
    """Return the permissions for the supplied access token."""
    return {"role": role}

@router.post("/seed")
async def run_seeder(count: int = Query(70)):
    """Seed database with synthetic data."""
    try:
        await seed_data(count=count)
        return {"status": "success", "message": f"Seeded {count} transactions."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Seeding failed: {str(e)}")

@router.get("/dashboard")
async def get_dashboard_metrics(db: AsyncSession = Depends(get_db)):
    """Aggregate batch metrics."""
    amount_stat = await db.execute(
        select(
            func.sum(Transaction.amount).label("total_at_risk"),
            func.count(Transaction.id).label("total_transactions"),
            func.sum(case((Transaction.status == 'recovered', Transaction.amount), else_=0)).label("recovered_amount"),
            func.sum(case((Transaction.status == 'recovered', 1), else_=0)).label("recovered_count"),
            func.sum(case((Transaction.status == 'exception', Transaction.amount), else_=0)).label("exception_amount"),
            func.sum(case((Transaction.status == 'exception', 1), else_=0)).label("exception_count")
        )
    )
    stats = amount_stat.first()

    total_at_risk = float(stats.total_at_risk or 0.0)
    recovered_amount = float(stats.recovered_amount or 0.0)
    recovery_rate_pct = (recovered_amount / total_at_risk * 100.0) if total_at_risk > 0 else 0.0

    return {
        "metrics": {
            "total_at_risk": total_at_risk,
            "total_count": int(stats.total_transactions or 0),
            "recovered_amount": recovered_amount,
            "recovered_count": int(stats.recovered_count or 0),
            "recovery_rate_pct": round(recovery_rate_pct, 2),
            "exception_amount": float(stats.exception_amount or 0.0),
            "exception_count": int(stats.exception_count or 0)
        }
    }

@router.get("/transactions")
async def list_transactions(
    status: str = Query(None),
    limit: int = Query(20),
    offset: int = Query(0),
    db: AsyncSession = Depends(get_db)
):
    """List transactions."""
    stmt = select(Transaction)
    if status:
        stmt = stmt.where(Transaction.status == status)

    count_stmt = select(func.count()).select_from(stmt.subquery())
    total = (await db.execute(count_stmt)).scalar() or 0

    stmt = stmt.order_by(desc(Transaction.created_at)).limit(limit).offset(offset)
    txs = (await db.execute(stmt)).scalars().all()

    tx_ids = [tx.id for tx in txs]
    attempt_counts = {}
    if tx_ids:
        attempts_stmt = select(
            Action.transaction_id,
            func.count(Action.id).label("attempt_count")
        ).where(Action.transaction_id.in_(tx_ids)).group_by(Action.transaction_id)
        for row in (await db.execute(attempts_stmt)).all():
            attempt_counts[row.transaction_id] = row.attempt_count

    items = [{
        "id": tx.id,
        "razorpay_order_id": tx.razorpay_order_id,
        "amount": tx.amount,
        "customer_email": tx.customer_email,
        "status": tx.status,
        "root_cause": tx.root_cause,
        "attempts": attempt_counts.get(tx.id, 0),
        "created_at": tx.created_at
    } for tx in txs]

    return {"total": total, "items": items}

@router.get("/transactions/{transaction_id}")
async def get_transaction_details(transaction_id: int, db: AsyncSession = Depends(get_db)):
    """Transaction details with audit trail."""
    tx = await db.get(Transaction, transaction_id)
    if not tx:
        raise HTTPException(status_code=404, detail="Transaction not found")

    actions_stmt = select(Action).where(Action.transaction_id == transaction_id).order_by(Action.created_at)
    actions = [{
        "id": a.id,
        "action_type": a.action_type,
        "reasoning": a.reasoning,
        "status": a.status,
        "attempt_number": a.attempt_number,
        "created_at": a.created_at,
        "executed_at": a.executed_at,
        "razorpay_link_url": a.razorpay_link_url
    } for a in (await db.execute(actions_stmt)).scalars().all()]

    audit_stmt = select(AuditLog).where(AuditLog.transaction_id == transaction_id).order_by(AuditLog.created_at)
    audit_log = [{
        "id": log.id,
        "actor": log.actor,
        "event": log.event,
        "detail_json": log.detail_json,
        "created_at": log.created_at
    } for log in (await db.execute(audit_stmt)).scalars().all()]

    return {
        "transaction": {
            "id": tx.id,
            "razorpay_order_id": tx.razorpay_order_id,
            "amount": tx.amount,
            "customer_email": tx.customer_email,
            "status": tx.status,
            "failure_reason": tx.failure_reason,
            "root_cause": tx.root_cause,
            "created_at": tx.created_at
        },
        "actions": actions,
        "audit_log": audit_log
    }

@router.post("/transactions/{transaction_id}/process")
async def process_transaction(transaction_id: int, db: AsyncSession = Depends(get_db)):
    """Run recovery pipeline on a transaction."""
    tx = await db.get(Transaction, transaction_id)
    if not tx:
        raise HTTPException(status_code=404, detail="Transaction not found")

    if not tx.root_cause:
        diag = await diagnose_transaction(tx.status, tx.failure_reason or "", tx.amount)
        tx.root_cause = diag.root_cause
        await log_audit(db, tx.id, "agent", "diagnosed", {"root_cause": diag.root_cause, "reason": diag.reason})
        await db.commit()

    decision = await evaluate_decision(db, tx)
    action_type = decision.get("action_type")

    if action_type in ["retry", "payment_link", "nudge", "escalate"]:
        action = await execute_action(db, tx, decision)
        return {
            "status": "success",
            "root_cause": tx.root_cause,
            "action": {"type": action.action_type, "status": action.status, "url": action.razorpay_link_url}
        }
    else:
        return {"status": "blocked", "root_cause": tx.root_cause, "reasoning": decision.get("reasoning")}

@router.put("/transactions/{transaction_id}/mark-recovered")
async def mark_transaction_recovered(transaction_id: int, db: AsyncSession = Depends(get_db)):
    """Mark a transaction as recovered (simulates payment success)."""
    tx = await db.get(Transaction, transaction_id)
    if not tx:
        raise HTTPException(status_code=404, detail="Transaction not found")

    tx.status = "recovered"
    await log_audit(db, tx.id, "user", "marked_recovered", {
        "note": "Transaction marked as recovered (simulated payment success)."
    })
    return {
        "status": "success",
        "transaction_id": tx.id,
        "message": "Transaction marked as recovered.",
        "recovered_amount": tx.amount
    }

@router.get("/policy-rules")
async def get_policy_rules(db: AsyncSession = Depends(get_db)):
    """List policy rules."""
    rules = (await db.execute(select(PolicyRule).order_by(PolicyRule.priority))).scalars().all()
    return [{
        "id": r.id,
        "name": r.name,
        "description": r.description,
        "active": r.active,
        "priority": r.priority
    } for r in rules]
