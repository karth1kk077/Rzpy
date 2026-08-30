import logging
import datetime
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.models import Transaction, Action
from app.executor.razorpay_client import create_payment_link
from app.guardrails.policy_engine import log_audit

logger = logging.getLogger(__name__)

async def execute_action(db: AsyncSession, transaction: Transaction, decision: dict) -> Action:
    """
    Executes the decided action on the transaction.
    Returns an Action record with execution results.
    """
    action_type = decision.get("action_type")
    reasoning = decision.get("reasoning")
    attempt_number = decision.get("attempt_number", 1)

    # Create initial action record
    action = Action(
        transaction_id=transaction.id,
        action_type=action_type,
        reasoning=reasoning,
        attempt_number=attempt_number,
        status="pending"
    )
    db.add(action)
    await db.flush()  # Get the action.id

    try:
        if action_type == "payment_link":
            result = await execute_payment_link(db, transaction, action)
        elif action_type == "retry":
            result = await execute_retry(db, transaction, action)
        elif action_type == "nudge":
            result = await execute_nudge(db, transaction, action)
        elif action_type == "escalate":
            result = await execute_escalate(db, transaction, action)
        elif action_type == "none":
            result = {"status": "none", "message": "No action taken due to guardrails."}
        else:
            result = {"status": "failed", "message": f"Unknown action type: {action_type}"}

        # Update action with result
        action.status = result.get("status", "failed")
        action.result_data = result
        action.executed_at = datetime.datetime.now(datetime.timezone.utc)

        # Update transaction's last_action_at
        transaction.last_action_at = action.executed_at

        await db.commit()
        return action

    except Exception as e:
        logger.error(f"Action execution failed for transaction {transaction.id}: {str(e)}")
        action.status = "failed"
        action.result_data = {"error": str(e)}
        action.executed_at = datetime.datetime.now(datetime.timezone.utc)
        await db.commit()
        return action

async def execute_payment_link(db: AsyncSession, transaction: Transaction, action: Action) -> dict:
    """Creates and sends a Razorpay payment link to the customer."""
    logger.info(f"Executing payment_link for transaction {transaction.id}")

    result = await create_payment_link(
        amount=transaction.amount,
        customer_name=transaction.customer_email.split("@")[0],  # Extract name from email
        customer_email=transaction.customer_email,
        customer_phone=transaction.customer_phone,
        description=f"Payment Recovery - Order {transaction.razorpay_order_id}"
    )

    if result.get("success"):
        action.razorpay_link_id = result.get("id")
        action.razorpay_link_url = result.get("short_url")

        await log_audit(db, transaction.id, "agent", "payment_link_created", {
            "link_id": result.get("id"),
            "link_url": result.get("short_url"),
            "is_simulated": result.get("is_simulated", False)
        })

        return {
            "status": "sent",
            "message": "Payment link created and ready",
            "link_id": result.get("id"),
            "link_url": result.get("short_url"),
            "is_simulated": result.get("is_simulated", False)
        }
    else:
        await log_audit(db, transaction.id, "agent", "payment_link_failed", {
            "error": result.get("error", "Unknown error")
        })
        return {
            "status": "failed",
            "message": "Failed to create payment link",
            "error": result.get("error")
        }

async def execute_retry(db: AsyncSession, transaction: Transaction, action: Action) -> dict:
    """Simulates an immediate retry for gateway timeouts."""
    logger.info(f"Executing retry for transaction {transaction.id}")

    await log_audit(db, transaction.id, "agent", "retry_attempted", {
        "attempt": action.attempt_number,
        "reason": "Gateway timeout recovery"
    })

    # In a real system, this would trigger actual payment retry via Razorpay
    # For demo purposes, we simulate success/failure
    import random
    simulated_success = random.random() > 0.5

    if simulated_success:
        transaction.status = "recovered"
        return {
            "status": "succeeded",
            "message": "Retry successful (simulated)",
            "simulated": True
        }
    else:
        return {
            "status": "failed",
            "message": "Retry failed - gateway still timing out (simulated)",
            "simulated": True
        }

async def execute_nudge(db: AsyncSession, transaction: Transaction, action: Action) -> dict:
    """Simulates sending a reminder nudge via email/SMS/WhatsApp."""
    logger.info(f"Executing nudge for transaction {transaction.id}")

    # Generate nudge message
    if transaction.status == "abandoned":
        message = f"Hi! You left items in your cart worth ₹{transaction.amount}. Complete your purchase now: [Cart Link]"
    else:
        message = f"Your payment of ₹{transaction.amount} couldn't be completed. Please try again: [Payment Link]"

    await log_audit(db, transaction.id, "agent", "nudge_sent", {
        "channel": "email_sms_whatsapp_simulated",
        "message": message,
        "attempt": action.attempt_number
    })

    return {
        "status": "sent",
        "message": "Nudge sent successfully (simulated)",
        "channel": "email_sms_whatsapp",
        "content": message,
        "simulated": True
    }

async def execute_escalate(db: AsyncSession, transaction: Transaction, action: Action) -> dict:
    """Escalates the transaction to manual operations/support."""
    logger.info(f"Executing escalate for transaction {transaction.id}")

    transaction.status = "exception"

    await log_audit(db, transaction.id, "agent", "escalated_to_human", {
        "reason": action.reasoning,
        "root_cause": transaction.root_cause,
        "attempt": action.attempt_number
    })

    return {
        "status": "succeeded",
        "message": "Transaction escalated to manual operations queue",
        "queue": "finance_ops_manual_review"
    }
