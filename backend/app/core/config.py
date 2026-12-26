"""Application settings, loaded from environment variables and the local .env file.

Every knob the app has lives here so that there is exactly one place to look
when a deployment behaves differently on another machine.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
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
    # Where the browser is sent after signing in. Leave it empty for the
    # single-port demo (the SPA is served by FastAPI itself, so the API URL is
    # the right one); set it to the Vite dev server when developing that way.
    frontend_base_url: str = ""

    # --- Google OAuth -----------------------------------------------------
    google_client_id: str = ""
    google_client_secret: str = ""
    google_hd: str = "gapp.nthu.edu.tw"

    # A second client, for vendors and administrators, whose accounts are not
    # NTHU ones. It has to be created in a personal Google Cloud project: a
    # client inside a Workspace only accepts that Workspace's accounts.
    # Leave it empty to use the ordinary client for everybody.
    google_vendor_client_id: str = ""
    google_vendor_client_secret: str = ""

    # --- LINE Pay ---------------------------------------------------------
    line_pay_channel_id: str = ""
    line_pay_channel_secret: str = ""
    line_pay_api_base: str = "https://sandbox-api-pay.line.me"
    line_pay_api_generation: str = "new"  # "new" -- verified against the sandbox

    # --- Access control ---------------------------------------------------
    admin_emails: str = ""
    consumer_email_domains: str = "gapp.nthu.edu.tw"

    # --- Demo helpers -----------------------------------------------------
    dev_login_enabled: bool = False

    # --- Uploads ----------------------------------------------------------
    # Where the uploaded pictures are stored; empty means "backend/media".
    media_dir: str = ""
    max_upload_bytes: int = 8 * 1024 * 1024

    # --- Business rules ---------------------------------------------------
    hold_minutes: int = 10
    cash_spending_cap_twd: int = 1000
    max_unpaid_cash_orders: int = 1

    # --- Derived helpers --------------------------------------------------
    @field_validator("database_url")
    @classmethod
    def _resolve_sqlite_path(cls, value: str) -> str:
        """Anchor a relative SQLite path to the backend directory.

        Without this, the database file would depend on the directory the
        server happened to be started from.
        """
        prefix = "sqlite:///"
        if not value.startswith(prefix):
            return value
        path = value[len(prefix) :]
        if path in ("", ":memory:") or path.startswith("/"):
            return value
        return f"{prefix}{(BACKEND_DIR / path).resolve().as_posix()}"

    @property
    def is_production(self) -> bool:
        return self.env.strip().lower() == "production"

    @property
    def frontend_url(self) -> str:
        """The URL of the single-page app (falls back to the API's own URL)."""
        return (self.frontend_base_url or self.public_base_url).rstrip("/")

    @property
    def media_path(self) -> Path:
        """The folder the uploaded pictures live in."""
        if self.media_dir:
            return Path(self.media_dir).resolve()
        return BACKEND_DIR / "media"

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
    def google_vendor_oauth_configured(self) -> bool:
        return bool(self.google_vendor_client_id and self.google_vendor_client_secret)

    @property
    def line_pay_configured(self) -> bool:
        return bool(self.line_pay_channel_id and self.line_pay_channel_secret)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the process-wide settings singleton."""
    return Settings()
