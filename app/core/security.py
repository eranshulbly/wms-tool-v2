"""Password hashing + JWT encode/decode.

Framework-agnostic (no FastAPI/DB imports) so user_auth.service can be
exercised without a running app. Callers translate exceptions to HTTP.
"""

import hashlib
import secrets
from datetime import UTC, datetime, timedelta

import bcrypt
import jwt

from app.core.config import settings


def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain: str, password_hash: str) -> bool:
    return bcrypt.checkpw(plain.encode("utf-8"), password_hash.encode("utf-8"))


def create_access_token(user_id: int, permissions: list[str]) -> str:
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "type": "access",
        "perms": permissions,
        "iat": now,
        "exp": now + timedelta(minutes=settings.access_token_expire_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def hash_refresh_token(raw_token: str) -> str:
    # SHA-256 avoids storing the bearer token verbatim (DB-leak protection).
    # The token itself is already a high-entropy signed JWT, so this isn't
    # standing in for bcrypt's job of resisting brute force of a low-entropy secret.
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def create_refresh_token(user_id: int) -> tuple[str, str, datetime]:
    """Returns (raw_token, token_hash, expires_at). Only the hash is stored."""
    now = datetime.now(UTC)
    expires_at = now + timedelta(days=settings.refresh_token_expire_days)
    payload = {
        "sub": str(user_id),
        "type": "refresh",
        "iat": now,
        "exp": expires_at,
        # iat/exp only carry second precision, so two refresh tokens issued for
        # the same user within the same second would otherwise be byte-identical
        # (and collide on the DB's token_hash UNIQUE constraint) — jti guarantees
        # uniqueness regardless of timing.
        "jti": secrets.token_urlsafe(16),
    }
    raw = jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)
    return raw, hash_refresh_token(raw), expires_at


def decode_token(token: str) -> dict:
    """Raises jwt.PyJWTError (or a subclass) on invalid/expired token."""
    return jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
