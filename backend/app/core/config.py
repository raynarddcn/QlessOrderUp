"""Application settings, loaded from environment variables and the local .env file.

Every knob the app has lives here so that there is exactly one place to look
when a deployment behaves differently on another machine.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/app/core/config.py -> backend/app/core -> backend/app -> backend
BACKEND_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    """Runtime configuration.

    Field names map to upper-case environment variables, e.g. ``hold_minutes``
    is read from ``HOLD_MINUTES``.
    """

    model_config = SettingsConfigDict(
        env_file=(REPO_ROOT / ".env", BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- Core -------------------------------------------------------------
    env: str = "development"
    database_url: str = f"sqlite:///{(BACKEND_DIR / 'app.db').as_posix()}"
    session_secret: str = "dev-only-insecure-secret"
    session_max_age_seconds: int = 60 * 60 * 12
    public_base_url: str = "http://localhost:8000"
    frontend_base_url: str = "http://localhost:5173"

    # --- Google OAuth -----------------------------------------------------
    google_client_id: str = ""
    google_client_secret: str = ""
    google_hd: str = "gapp.nthu.edu.tw"

    # --- LINE Pay ---------------------------------------------------------
    line_pay_channel_id: str = ""
    line_pay_channel_secret: str = ""
    line_pay_api_base: str = "https://sandbox-api-pay.line.me"
    line_pay_api_generation: str = "classic"  # "classic" | "new"

    # --- Access control ---------------------------------------------------
    admin_emails: str = ""
    consumer_email_domains: str = "gapp.nthu.edu.tw"

    # --- Demo helpers -----------------------------------------------------
    dev_login_enabled: bool = False

    # --- Business rules ---------------------------------------------------
    hold_minutes: int = 10
    cash_spending_cap_twd: int = 500
    max_unpaid_cash_orders: int = 1

    # --- Derived helpers --------------------------------------------------
    @property
    def is_production(self) -> bool:
        return self.env.strip().lower() == "production"

    @property
    def admin_email_set(self) -> set[str]:
        return {e.strip().lower() for e in self.admin_emails.split(",") if e.strip()}

    @property
    def consumer_domain_set(self) -> set[str]:
        return {
            d.strip().lower().lstrip("@")
            for d in self.consumer_email_domains.split(",")
            if d.strip()
        }

    @property
    def google_oauth_configured(self) -> bool:
        return bool(self.google_client_id and self.google_client_secret)

    @property
    def line_pay_configured(self) -> bool:
        return bool(self.line_pay_channel_id and self.line_pay_channel_secret)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the process-wide settings singleton."""
    return Settings()
