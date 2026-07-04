from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings, loaded from environment variables / .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Application
    app_name: str = "WMS v2 API"
    environment: str = "development"
    debug: bool = True

    # Database — SQLAlchemy URL (PostgreSQL via psycopg 3)
    database_url: str = "postgresql+psycopg://wms:wms@localhost:5432/wms_v2"

    # Auth — JWT signing + token lifetimes
    jwt_secret: str = "dev-secret-change-me-in-production-please"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 14


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
