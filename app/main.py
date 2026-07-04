from fastapi import FastAPI

from app.api.routes import health
from app.core.config import settings
from app.core.database import SessionLocal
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

    @app.get("/")
    def root() -> dict:
        return {"service": settings.app_name, "environment": settings.environment}

    return app


app = create_app()
