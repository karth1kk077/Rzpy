import logging
import razorpay
from app.config import settings

logger = logging.getLogger(__name__)

def get_razorpay_client():
    """Initializes and returns Razorpay client if configured, else returns None."""
    key_id = settings.RAZORPAY_KEY_ID
    key_secret = settings.RAZORPAY_KEY_SECRET

    if not key_id or "placeholder" in key_id or not key_secret or "placeholder" in key_secret:
        logger.warning("Razorpay API keys not configured. Operating in simulated mode.")
        return None

    try:
        client = razorpay.Client(auth=(key_id, key_secret))
        return client
    except Exception as e:
        logger.error(f"Failed to initialize Razorpay Client: {str(e)}")
        return None

async def create_payment_link(amount: float, customer_name: str, customer_email: str, customer_phone: str, description: str) -> dict:
    """Creates a real Razorpay Payment Link in test mode or mock if keys unavailable."""
    client = get_razorpay_client()
    amount_in_paise = int(amount * 100)

    if client is None:
        import uuid
        mock_id = f"pl_mock_{uuid.uuid4().hex[:10]}"
        return {
            "success": True,
            "id": mock_id,
            "short_url": f"https://rzp.io/i/mock_{mock_id}",
            "status": "created",
            "is_simulated": True
        }

    try:
        payload = {
            "amount": amount_in_paise,
            "currency": "INR",
            "accept_partial": False,
            "description": description,
            "customer": {
                "name": customer_name,
                "email": customer_email,
                "contact": customer_phone
            },
            "notify": {"sms": False, "email": False},
            "reminder_enable": False
        }

        response = client.payment_link.create(payload)
        logger.info(f"Successfully created Razorpay Payment Link: {response.get('id')}")
        return {
            "success": True,
            "id": response.get("id"),
            "short_url": response.get("short_url"),
            "status": response.get("status"),
            "is_simulated": False
        }
    except Exception as e:
        logger.error(f"Razorpay Payment Link creation failed: {str(e)}")
        import uuid
        mock_id = f"pl_failed_mock_{uuid.uuid4().hex[:10]}"
        return {
            "success": False,
            "error": str(e),
            "id": mock_id,
            "short_url": f"https://rzp.io/i/fallback_{mock_id}",
            "status": "failed",
            "is_simulated": True
        }
