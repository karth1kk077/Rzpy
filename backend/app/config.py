import os
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    RAZORPAY_KEY_ID: str = "rzp_test_placeholder"
    RAZORPAY_KEY_SECRET: str = "placeholder_secret"
    GEMINI_API_KEY: str = "placeholder_gemini_key"
    DATABASE_URL: str = "sqlite+aiosqlite:///./payment_recovery.db"

    # Policy Config
    MAX_RECOVERY_ATTEMPTS: int = 3
    COOLDOWN_HOURS: int = 6
    MAX_TRANSACTION_AGE_DAYS: int = 7

    # Environment configs
    model_config = SettingsConfigDict(
        env_file=os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env"),
        env_file_encoding="utf-8",
        extra="ignore"
    )


def is_placeholder_key(value: str) -> bool:
    """True when a secret holds a placeholder/sentinel value, never a real key.

    Used to detect that an external provider key was never configured so the
    caller can take the deterministic fallback path instead of making a live
    (and potentially slow or rate-limited) API call with a bogus key.
    """
    if not value:
        return True
    lowered = value.strip().lower()
    return "placeholder" in lowered or "xxxx" in lowered or lowered.startswith("your_")


settings = Settings()
