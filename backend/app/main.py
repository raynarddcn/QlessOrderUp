"""OrderUp FastAPI application.

The app serves both the JSON API and (once the frontend has been built) the
compiled Vue single-page app, so that a demo only needs one process and one
URL.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from app.api.routers import admin as admin_router
from app.api.routers import auth as auth_router
from app.api.routers import catalog as catalog_router
from app.api.routers import events as events_router
from app.api.routers import groups as groups_router
from app.api.routers import notifications as notifications_router
from app.api.routers import orders as orders_router
from app.api.routers import payments as payments_router
from app.api.routers import vendor as vendor_router
from app.core import i18n
from app.core.config import get_settings
from app.core.errors import register_error_handlers
from app.core.events import broker

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-8s %(name)s: %(message)s")
logger = logging.getLogger("orderup")

# backend/app/main.py -> backend/app/static
STATIC_DIR = Path(__file__).resolve().parent / "static"
INDEX_HTML = STATIC_DIR / "index.html"

# Origins the Vite dev server may call the API from.
DEV_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:8000",
    "http://127.0.0.1:8000",
]


class ImmutableStaticFiles(StaticFiles):
    """Static files that never change under the same name.

    An uploaded photo gets a fresh name every time it is replaced, so the
    browser may keep it for a year.
    """

    def file_response(self, *args, **kwargs):
        response = super().file_response(*args, **kwargs)
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Bind the event broker to the running loop and sweep the expired holds."""
    broker.bind_loop(asyncio.get_running_loop())

    sweeper = asyncio.create_task(_expire_holds_forever())
    logger.info("OrderUp API ready")
    try:
        yield
    finally:
        sweeper.cancel()
        with suppress(asyncio.CancelledError):
            await sweeper


async def _expire_holds_forever() -> None:
    """Release the holds that have run out, every half minute.

    The same sweep closes the group orders whose deadline has passed: a
    member who has not paid by then is dropped from the group.
    """
    from app.db.session import session_scope
    from app.services.group import expire_groups
    from app.services.hold import expire_holds

    while True:
        await asyncio.sleep(30)
        try:
            with session_scope() as db:
                released = expire_holds(db)
                closed = expire_groups(db)
            if released:
                logger.info("Released %s expired hold(s)", released)
            if closed:
                logger.info("Closed %s expired group order(s)", closed)
        except Exception:  # noqa: BLE001 - the sweeper must not die
            logger.exception("The hold sweeper failed")


def create_app() -> FastAPI:
    """Build and configure the FastAPI application."""
    settings = get_settings()

    app = FastAPI(
        title="OrderUp API",
        version="0.1.0",
        description="Backend for the OrderUp NTHU canteen preorder app.",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=DEV_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    # Authlib stores the OAuth state and PKCE verifier in the Starlette
    # session. This cookie is short-lived and separate from our own session
    # cookie, which lives in the database.
    app.add_middleware(
        SessionMiddleware,
        secret_key=settings.session_secret,
        session_cookie="orderup_oauth_state",
        max_age=600,
        same_site="lax",
        https_only=settings.public_base_url.startswith("https://"),
    )
    register_error_handlers(app)
    app.include_router(auth_router.router)
    app.include_router(admin_router.router)
    app.include_router(catalog_router.router)
    app.include_router(events_router.router)
    app.include_router(groups_router.router)
    app.include_router(notifications_router.router)
    app.include_router(orders_router.router)
    app.include_router(payments_router.router)
    app.include_router(vendor_router.router)

    # --- Meta endpoints ----------------------------------------------------
    @app.get("/api/health", tags=["meta"])
    def health() -> dict:
        """Liveness probe used by the tunnel and by the test suite."""
        return {
            "status": "ok",
            "app": "OrderUp",
            "env": settings.env,
            "google_oauth_configured": settings.google_oauth_configured,
            "line_pay_configured": settings.line_pay_configured,
            "dev_login_enabled": settings.dev_login_enabled,
        }

    @app.get("/api/config", tags=["meta"])
    def public_config() -> dict:
        """Configuration the SPA is allowed to know about."""
        return {
            "app_name": "OrderUp",
            "supported_langs": list(i18n.SUPPORTED_LANGS),
            "dev_login_enabled": settings.dev_login_enabled,
            "google_oauth_configured": settings.google_oauth_configured,
            "line_pay_configured": settings.line_pay_configured,
            "cash_spending_cap_twd": settings.cash_spending_cap_twd,
            "max_unpaid_cash_orders": settings.max_unpaid_cash_orders,
        }

    @app.get("/api/i18n/{lang}", tags=["meta"])
    def i18n_bundle(lang: str) -> dict:
        """Return the UI strings for one language."""
        return i18n.strings(lang)

    # --- Uploaded pictures -------------------------------------------------
    media_dir = settings.media_path
    media_dir.mkdir(parents=True, exist_ok=True)
    app.mount(
        "/media",
        ImmutableStaticFiles(directory=media_dir),
        name="media",
    )

    # --- Static SPA --------------------------------------------------------
    if STATIC_DIR.exists():
        assets_dir = STATIC_DIR / "assets"
        if assets_dir.exists():
            app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        def spa(full_path: str):
            """Serve the single-page app, letting the client router handle paths."""
            if full_path.startswith("api/"):
                return JSONResponse(
                    status_code=404,
                    content={"error": {"code": "not_found", "message": "Unknown API route."}},
                )
            candidate = (STATIC_DIR / full_path).resolve()
            if full_path and candidate.is_file() and STATIC_DIR.resolve() in candidate.parents:
                return FileResponse(candidate)
            if INDEX_HTML.exists():
                return FileResponse(INDEX_HTML)
            return JSONResponse(
                status_code=404,
                content={
                    "error": {
                        "code": "spa_not_built",
                        "message": "Frontend build missing. Run `mise run build`.",
                    }
                },
            )
    else:
        @app.get("/", include_in_schema=False)
        def root() -> dict:
            return {
                "app": "OrderUp",
                "message": "API is running. The frontend build is not present yet.",
                "docs": "/docs",
            }

    return app


app = create_app()
