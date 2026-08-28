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

settings = Settings()
