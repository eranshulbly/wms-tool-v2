from fastapi import FastAPI

from app.api.routes import health
from app.core.config import settings

app = FastAPI(title=settings.app_name)

app.include_router(health.router)


@app.get("/")
def root() -> dict:
    return {"service": settings.app_name, "environment": settings.environment}
