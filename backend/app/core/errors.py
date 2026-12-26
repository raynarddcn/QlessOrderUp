"""Application error types and the handlers that turn them into JSON responses."""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)


class AppError(Exception):
    """Base class for expected, user-facing failures.

    Raising one of these produces a clean JSON error body instead of a 500.
    """

    status_code = 400
    code = "app_error"

    def __init__(
        self,
        message: str,
        *,
        code: str | None = None,
        details: dict | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        # A refusal may carry its own code, so the interface can say the
        # right thing in the customer's language rather than repeating the
        # English message.
        if code is not None:
            self.code = code
        self.details = details or {}

    def to_payload(self) -> dict:
        return {"error": {"code": self.code, "message": self.message, "details": self.details}}


class NotFoundError(AppError):
    status_code = 404
    code = "not_found"


class ValidationError(AppError):
    status_code = 422
    code = "validation_error"


class PermissionError_(AppError):
    """Raised when the signed-in user is not allowed to perform an action."""

    status_code = 403
    code = "forbidden"


class AuthError(AppError):
    """Raised when the request has no valid session."""

    status_code = 401
    code = "unauthenticated"


class ConflictError(AppError):
    """Raised when the request collides with the current state (e.g. sold out)."""

    status_code = 409
    code = "conflict"


class PaymentError(AppError):
    """Raised when the payment provider rejects or cannot complete a payment."""

    status_code = 402
    code = "payment_error"


def register_error_handlers(app: FastAPI) -> None:
    """Attach the JSON error handlers to an application."""

    @app.exception_handler(AppError)
    async def _handle_app_error(_request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content=exc.to_payload())

    @app.exception_handler(StarletteHTTPException)
    async def _handle_http_exception(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        """Keep the API error envelope consistent for framework-level errors."""
        if request.url.path.startswith("/api/"):
            return JSONResponse(
                status_code=exc.status_code,
                content={
                    "error": {
                        "code": "not_found" if exc.status_code == 404 else "http_error",
                        "message": str(exc.detail),
                        "details": {},
                    }
                },
            )
        # Non-API paths are handled by the SPA fallback in main.py.
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})

    @app.exception_handler(Exception)
    async def _handle_unexpected(_request: Request, exc: Exception) -> JSONResponse:
        logger.exception("unhandled error", exc_info=exc)
        return JSONResponse(
            status_code=500,
            content={"error": {"code": "internal_error", "message": "Something went wrong."}},
        )
