from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import HTMLResponse, RedirectResponse

from app.api.routes import health
from app.core.config import settings
from app.core.database import SessionLocal

WEB_DIR = Path(__file__).parent / "web"
from app.modules.assignment.handlers import register_handlers
from app.modules.assignment.router import router as assignment_router
from app.modules.catalog.router import router as catalog_router
from app.modules.inventory.router import router as inventory_router
from app.modules.order.router import router as order_router
from app.modules.user_auth.bootstrap import seed_first_admin, seed_rbac
from app.modules.user_auth.router import router as user_auth_router


def create_app() -> FastAPI:
    app = FastAPI(title=settings.app_name)

    # Infrastructure routes
    app.include_router(health.router)

    # Module routes
    app.include_router(user_auth_router)
    app.include_router(catalog_router)
    app.include_router(order_router)
    app.include_router(inventory_router)
    app.include_router(assignment_router)

    # Wire up cross-module event subscriptions
    register_handlers()

    @app.on_event("startup")
    def _seed_on_startup() -> None:
        # Deferred to the ASGI startup event (not run at plain import time) so
        # importing this module — e.g. from tests, which use their own DB and
        # never trigger lifespan via a bare TestClient — doesn't require a live
        # database connection. Both seed functions are idempotent no-ops after
        # the first successful run.
        with SessionLocal() as db:
            seed_rbac(db)
            seed_first_admin(db)

    @app.get("/", include_in_schema=False)
    def root() -> RedirectResponse:
        # Send browsers straight to the web UI; the JSON service info moves to /info.
        return RedirectResponse(url="/app")

    @app.get("/info")
    def info() -> dict:
        return {"service": settings.app_name, "environment": settings.environment}

    @app.get("/app", response_class=HTMLResponse, include_in_schema=False)
    def web_app() -> HTMLResponse:
        return HTMLResponse((WEB_DIR / "index.html").read_text(encoding="utf-8"))

    return app


app = create_app()
