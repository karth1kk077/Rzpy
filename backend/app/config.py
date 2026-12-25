import os
import re
from pydantic import SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    RAZORPAY_KEY_ID: str = "rzp_test_placeholder"
    RAZORPAY_KEY_SECRET: str = "placeholder_secret"
    GEMINI_API_KEY: str = "placeholder_gemini_key"
    DATABASE_URL: str = "sqlite+aiosqlite:///./payment_recovery.db"

    API_VIEWER_TOKEN: SecretStr | None = None
    API_OPERATOR_TOKEN: SecretStr | None = None
    API_ALLOWED_ORIGINS: list[str] = ["http://127.0.0.1:3000", "http://localhost:3000"]

    # Policy Config
    MAX_RECOVERY_ATTEMPTS: int = 3
    COOLDOWN_HOURS: int = 6
    MAX_TRANSACTION_AGE_DAYS: int = 7

    # Environment configs
    model_config = SettingsConfigDict(
        env_file=os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )

    @field_validator("API_VIEWER_TOKEN", "API_OPERATOR_TOKEN")
    @classmethod
    def validate_api_token(cls, token: SecretStr | None) -> SecretStr | None:
        if token is not None and not re.fullmatch(r"[0-9a-f]{64}", token.get_secret_value()):
            raise ValueError("Generate the API token with secrets.token_hex(32)")
        return token

    @model_validator(mode="after")
    def validate_distinct_api_tokens(self):
        if self.API_VIEWER_TOKEN is not None and self.API_VIEWER_TOKEN == self.API_OPERATOR_TOKEN:
            raise ValueError("Viewer and operator tokens must be different")
        return self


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
