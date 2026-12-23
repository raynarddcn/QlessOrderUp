"""Google OAuth client registration.

The client is registered lazily so the app still starts when no Google
credentials are configured (the local demo login covers that case).
"""

from __future__ import annotations

from authlib.integrations.starlette_client import OAuth

from app.core.config import get_settings

_oauth = OAuth()
_google_registered = False


def get_oauth_registry() -> OAuth | None:
    """The Authlib registry, or ``None`` when Google OAuth is not configured."""
    global _google_registered

    settings = get_settings()
    if not settings.google_oauth_configured:
        return None

    if not _google_registered:
        _oauth.register(
            name="google",
            client_id=settings.google_client_id,
            client_secret=settings.google_client_secret,
            server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
            client_kwargs={"scope": "openid email profile"},
        )
        _google_registered = True
    return _oauth
