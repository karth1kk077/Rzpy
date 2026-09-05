import os
import json
import logging
from pydantic import BaseModel, Field
import google.generativeai as genai
from app.config import settings, is_placeholder_key

logger = logging.getLogger(__name__)

# Upper bound for a single Gemini classification call. Without this, a
# rate-limited or momentarily failing API can hang the request indefinitely.
GEMINI_REQUEST_TIMEOUT_SECONDS = 15

class DiagnosisResponse(BaseModel):
    root_cause: str = Field(
        ...,
        description="Exactly one of: insufficient_funds, auth_failure, gateway_timeout, checkout_abandonment, risk_flagged, unknown"
    )
    confidence: float = Field(
        ...,
        description="Confidence score between 0.0 and 1.0"
    )
    reason: str = Field(
        ...,
        description="A clear one-sentence explanation of why it was classified into this bucket based on the failure criteria."
    )

def rule_based_fallback_diagnose(status: str, failure_reason: str) -> DiagnosisResponse:
    """Deterministic fallback classifier when Gemini API is unavailable or returns an error."""
    logger.info("Executing rule-based fallback diagnosis")

    if not failure_reason or status == "abandoned":
        return DiagnosisResponse(
            root_cause="checkout_abandonment",
            confidence=1.0,
            reason="No payment attempt was recorded; checkout session was abandoned by customer."
        )

    reason_lower = failure_reason.lower()

    # 1. Risk Flagged
    if "velocity" in reason_lower or "suspicious" in reason_lower or "fraud" in reason_lower or "blocked" in reason_lower or "limit exceeded" in reason_lower:
        return DiagnosisResponse(
            root_cause="risk_flagged",
            confidence=0.9,
            reason="Transaction matched potential warning flags or high velocity thresholds."
        )

    # 2. Insufficient Funds
    if "insufficient" in reason_lower or "low balance" in reason_lower or "balance" in reason_lower:
        return DiagnosisResponse(
            root_cause="insufficient_funds",
            confidence=0.95,
            reason="Bank declined transaction due to insufficient funds in customer card or bank account."
        )

    # 3. Auth Failure / OTP
    if "otp" in reason_lower or "3ds" in reason_lower or "time out" in reason_lower or "canceled" in reason_lower or "timeout" in reason_lower or "incorrect" in reason_lower:
        if "gateway" not in reason_lower and "bank" not in reason_lower:
            return DiagnosisResponse(
                root_cause="auth_failure",
                confidence=0.85,
                reason="Customer failed or timed out during the 3DS verification and OTP authorization process."
            )

    # 4. Bank / Gateway Timeout
    if "timeout" in reason_lower or "gateway" in reason_lower or "down" in reason_lower or "network" in reason_lower or "latency" in reason_lower or "connection" in reason_lower:
        return DiagnosisResponse(
            root_cause="gateway_timeout",
            confidence=0.9,
            reason="Downstream gateway or partner bank experienced connection reset or timeout."
        )

    # Fallback to unknown
    return DiagnosisResponse(
        root_cause="unknown",
        confidence=0.5,
        reason=f"Raw gateway response '{failure_reason[:40]}...' could not be definitively classified."
    )

async def diagnose_transaction(status: str, failure_reason: str, amount: float) -> DiagnosisResponse:
    """
    Diagnose the root cause of a failed payment or checkout abandonment using Gemini.
    Falls back to a deterministic rule-based engine if Gemini is not configured or fails.
    """
    # Check if Gemini key is present and configured
    api_key = settings.GEMINI_API_KEY
    if is_placeholder_key(api_key):
        logger.warning("Gemini API key not configured. Using rule-based fallback.")
        return rule_based_fallback_diagnose(status, failure_reason)

    try:
        genai.configure(api_key=api_key)

        # We use a stable flash model suitable for fast classification
        model = genai.GenerativeModel('gemini-1.5-flash')

        prompt = f"""
        Analyze the following payment checkout event.
        Status: {status}
        Amount: INR {amount}
        Failure Reason text: {failure_reason}

        Your task is to classify this failed/abandoned transaction event into exactly one of these root causes:
        1. insufficient_funds: Low balance, funds decline.
        2. auth_failure: Canceled OTP, 3DS authentication timeout, incorrect OTP, credentials failure.
        3. gateway_timeout: Network drop-off, gate keeper timeout, bank gateway is down.
        4. checkout_abandonment: Cart details present, but customer didn't complete / initiate payment steps.
        5. risk_flagged: Security warning, velocity card limit exceeded, fraud detection flag, blocked account.
        6. unknown: Unclassified gateway errors or system errors.

        If confidence < 0.6, classify as 'unknown'.
        """

        # Request structured JSON format conforming to our schema.
        # request_options enforces a hard timeout so a rate-limited or stuck
        # Gemini API degrades to the deterministic fallback instead of hanging.
        response = model.generate_content(
            prompt,
            generation_config=genai.GenerationConfig(
                response_mime_type="application/json",
                response_schema=DiagnosisResponse
            ),
            request_options={"timeout": GEMINI_REQUEST_TIMEOUT_SECONDS}
        )

        # Parse output JSON
        data = json.loads(response.text)
        return DiagnosisResponse(**data)

    except Exception as e:
        logger.error(f"Gemini diagnosis failed with error: {str(e)}. Falling back to rules.")
        return rule_based_fallback_diagnose(status, failure_reason)
