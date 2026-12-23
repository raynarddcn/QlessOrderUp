"""Authentication endpoints.

The Google OAuth flow and role routing arrive in milestone M1; the scaffold
here already exposes the shape the frontend expects so the SPA can be built
against it from day one.
"""

from __future__ import annotations

from fastapi import APIRouter, Request, Response

from app.core.config import get_settings
from app.core.errors import AuthError

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.get("/me")
def whoami(request: Request) -> dict:
    """Return the signed-in user, or raise 401 when there is no session."""
    user = getattr(request.state, "user", None)
    if user is None:
        raise AuthError("Not signed in.")
    return {
        "id": user.id,
        "email": user.email,
        "name": user.name,
        "role": user.role,
    }


@router.post("/logout")
def logout(response: Response) -> Response:
    """End the current session."""
    response.delete_cookie("orderup_session")
    return Response(status_code=204)


@router.get("/google/login")
def google_login() -> dict:
    """Start the Google OAuth flow (implemented in milestone M1)."""
    settings = get_settings()
    if not settings.google_oauth_configured:
        raise AuthError(
            "Google OAuth is not configured. Set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET in .env."
        )
    raise AuthError("Google OAuth is not wired up yet (milestone M1).")
