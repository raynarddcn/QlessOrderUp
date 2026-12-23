"""Authentication endpoints: Google OAuth, the demo login, and the session.

The role of the account is decided by ``services.auth.resolve_role``; this
module only moves the browser between the identity provider, the API and the
single-page app.
"""

from __future__ import annotations

import logging
from urllib.parse import quote

from authlib.integrations.base_client.errors import OAuthError
from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.deps import get_current_user
from app.core.errors import AuthError, PermissionError_
from app.core.oauth import get_oauth_registry
from app.core.security import (
    SESSION_COOKIE,
    clear_session_cookie,
    create_session,
    revoke_session,
    set_session_cookie,
)
from app.db.session import get_db
from app.models.user import User
from app.services.auth import (
    ROLE_ADMIN,
    ROLE_CONSUMER,
    ROLE_VENDOR,
    GoogleProfile,
    dev_sign_in,
    sign_in_with_google,
    stall_ids_for,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])
logger = logging.getLogger(__name__)

#: Where each role lands after signing in.
ROLE_HOME = {
    ROLE_ADMIN: "/admin",
    ROLE_VENDOR: "/vendor",
    ROLE_CONSUMER: "/",
}


class DevLoginRequest(BaseModel):
    """Body of the local demo login."""

    email: str = Field(..., max_length=255)
    role: str | None = Field(default=None, description="admin | vendor | consumer")


def _landing_url(role: str) -> str:
    settings = get_settings()
    path = ROLE_HOME.get(role, "/")
    return f"{settings.frontend_url}{path}"


def _failure_redirect(error: Exception) -> RedirectResponse:
    """Send the browser back to the sign-in page with the reason attached."""
    settings = get_settings()
    if isinstance(error, OAuthError):
        detail = error.description or error.error or "unknown_error"
    else:
        detail = getattr(error, "message", None) or str(error)
    return RedirectResponse(
        url=f"{settings.frontend_url}/signin?error={quote(detail)}", status_code=302
    )


@router.get("/me")
def whoami(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    """The signed-in user, their role and the stalls they manage."""
    return {
        "id": user.id,
        "email": user.email,
        "name": user.name,
        "role": user.role,
        "lang": user.lang,
        "stall_ids": stall_ids_for(db, user),
        "cash_banned": user.cash_banned,
        "no_show_count": user.no_show_count,
    }


@router.post("/logout")
def logout(request: Request, response: Response, db: Session = Depends(get_db)) -> Response:
    """End the current session."""
    revoke_session(db, request.cookies.get(SESSION_COOKIE))
    clear_session_cookie(response)
    return Response(status_code=204)


@router.get("/google/login")
async def google_login(request: Request) -> RedirectResponse:
    """Start the Google OAuth flow."""
    registry = get_oauth_registry()
    if registry is None:
        raise AuthError(
            "Google OAuth is not configured. Set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET in .env."
        )
    settings = get_settings()
    redirect_uri = f"{settings.public_base_url.rstrip('/')}/api/auth/google/callback"
    return await registry.google.authorize_redirect(request, redirect_uri, hd=settings.google_hd)


@router.get("/google/callback")
async def google_callback(request: Request, db: Session = Depends(get_db)) -> RedirectResponse:
    """Finish the Google OAuth flow and start a session."""
    registry = get_oauth_registry()
    if registry is None:
        raise AuthError("Google OAuth is not configured.")

    try:
        token = await registry.google.authorize_access_token(request)
    except OAuthError as error:
        # A stale state, a replayed code or a declined consent screen all
        # land here. Send the browser back to the sign-in page with the
        # reason instead of showing an error page.
        logger.warning("Google sign-in failed: %s", error)
        return _failure_redirect(error)

    info = token.get("userinfo") or {}
    if not info:
        try:
            userinfo = await registry.google.userinfo(token=token)
        except OAuthError as error:  # pragma: no cover - network dependent
            logger.warning("Could not read the Google profile: %s", error)
            return _failure_redirect(error)
        info = dict(userinfo)

    profile = GoogleProfile(
        sub=str(info.get("sub", "")),
        email=str(info.get("email", "")),
        email_verified=bool(info.get("email_verified", False)),
        name=str(info.get("name", "")),
    )

    try:
        user = sign_in_with_google(db, profile)
    except PermissionError_ as error:
        logger.info("Rejected sign-in for %s", profile.email)
        return _failure_redirect(error)

    record = create_session(db, user)
    response = RedirectResponse(url=_landing_url(user.role), status_code=302)
    set_session_cookie(response, record.id)
    return response


@router.post("/dev/login")
def dev_login(payload: DevLoginRequest, db: Session = Depends(get_db)) -> Response:
    """Sign in without Google, for local demos only.

    Google OAuth apps in "testing" mode only allow listed test users, so the
    demo needs a way in that does not depend on the OAuth verification
    succeeding. This route is disabled unless ``DEV_LOGIN_ENABLED`` is set.
    """
    settings = get_settings()
    if settings.is_production:
        raise PermissionError_("The demo login is disabled in production.")
    if not settings.dev_login_enabled:
        raise PermissionError_("The demo login is disabled. Set DEV_LOGIN_ENABLED=true to use it.")

    user = dev_sign_in(db, payload.email, payload.role)
    record = create_session(db, user)
    response = Response(status_code=204)
    set_session_cookie(response, record.id)
    return response
