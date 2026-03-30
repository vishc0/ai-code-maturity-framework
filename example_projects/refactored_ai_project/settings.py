"""
settings.py — Application configuration.
All external config loaded from environment. No secrets in source.
"""
import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    database_url: str = os.environ.get("DATABASE_URL", "postgresql://localhost/payments")
    stripe_secret_key: str = os.environ.get("STRIPE_SECRET_KEY", "")
    stripe_api_url: str = os.environ.get("STRIPE_API_URL", "https://api.stripe.com/v1")
    sendgrid_api_key: str = os.environ.get("SENDGRID_API_KEY", "")
    log_level: str = os.environ.get("LOG_LEVEL", "INFO")

    def validate(self) -> None:
        required = ["stripe_secret_key", "sendgrid_api_key", "database_url"]
        for field in required:
            if not getattr(self, field):
                raise EnvironmentError(f"Required setting '{field}' not set.")


settings = Settings()
