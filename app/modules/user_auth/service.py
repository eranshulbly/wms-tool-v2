"""Public business logic for the user_auth module.

This file is the module's public API. Other modules may import and call these
functions (e.g. order asks "does this dealer exist?"), but must NOT reach into
models/schemas directly. When this module becomes its own service, these calls
become HTTP/RPC calls and the signatures stay the same.
"""

from datetime import UTC, datetime

import jwt as pyjwt
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    hash_refresh_token,
    verify_password,
)
from app.modules.user_auth.constants import DealerStatus, PermissionCode, UserStatus
from app.modules.user_auth.models import (
    Dealer,
    Permission,
    RefreshToken,
    Role,
    RolePermission,
    User,
    UserRole,
    UserWarehouseAccess,
)


class AuthError(Exception):
    """Invalid credentials or inactive/blocked account."""


class NotFoundError(Exception):
    pass


class ConflictError(Exception):
    """Unique constraint violation (username/email/dealer_code taken)."""


# ---- permission / warehouse resolution (used by dependencies + other modules) ----


def get_user_permissions(db: Session, user_id: int) -> list[str]:
    rows = (
        db.execute(
            select(Permission.code)
            .join(RolePermission, RolePermission.permission_id == Permission.permission_id)
            .join(UserRole, UserRole.role_id == RolePermission.role_id)
            .where(UserRole.user_id == user_id)
            .distinct()
        )
        .scalars()
        .all()
    )
    return list(rows)


def get_user_warehouse_ids(db: Session, user_id: int) -> tuple[list[int], bool]:
    """Returns (warehouse_ids, has_all). has_all=True means the user holds
    warehouse:all — callers should treat this as "no restriction" rather than
    iterating an empty/partial list."""
    perms = get_user_permissions(db, user_id)
    if PermissionCode.WAREHOUSE_ALL.value in perms:
        return [], True
    ids = db.execute(
        select(UserWarehouseAccess.warehouse_id).where(UserWarehouseAccess.user_id == user_id)
    ).scalars().all()
    return list(ids), False


def user_has_warehouse_access(db: Session, user_id: int, warehouse_id: int) -> bool:
    ids, has_all = get_user_warehouse_ids(db, user_id)
    return has_all or warehouse_id in ids


# ---- auth flow ----


def authenticate(db: Session, username: str, password: str) -> User:
    user = db.scalar(select(User).where(User.username == username))
    if user is None or not verify_password(password, user.password_hash):
        raise AuthError("Invalid username or password")
    if user.status != UserStatus.ACTIVE.value:
        raise AuthError(f"Account is {user.status}")
    return user


def issue_tokens(db: Session, user: User) -> tuple[str, str]:
    perms = get_user_permissions(db, user.user_id)
    access = create_access_token(user.user_id, perms)
    raw_refresh, refresh_hash, expires_at = create_refresh_token(user.user_id)
    db.add(RefreshToken(user_id=user.user_id, token_hash=refresh_hash, expires_at=expires_at))
    user.last_login_at = datetime.now(UTC)
    db.commit()
    return access, raw_refresh


def login(db: Session, username: str, password: str) -> tuple[str, str]:
    user = authenticate(db, username, password)
    return issue_tokens(db, user)


def refresh_access_token(db: Session, raw_refresh_token: str) -> tuple[str, str]:
    """Validates the refresh token (signature + DB row not revoked/expired),
    rotates it (revoke old, issue new), returns (new_access, new_refresh)."""
    try:
        payload = decode_token(raw_refresh_token)
    except pyjwt.PyJWTError as exc:
        raise AuthError("Invalid refresh token") from exc
    if payload.get("type") != "refresh":
        raise AuthError("Invalid token type")

    token_hash = hash_refresh_token(raw_refresh_token)
    row = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == token_hash))
    now = datetime.now(UTC)
    # Some DB drivers (e.g. SQLite) don't round-trip tzinfo even through a
    # DateTime(timezone=True) column — treat a naive value as UTC rather than
    # let it blow up the comparison below.
    expires_at = row.expires_at if row is not None else None
    if expires_at is not None and expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)
    if row is None or row.revoked_at is not None or expires_at < now:
        raise AuthError("Refresh token invalid or expired")

    user = db.get(User, row.user_id)
    if user is None or user.status != UserStatus.ACTIVE.value:
        raise AuthError("Account not active")

    row.revoked_at = now  # rotate: revoke old before issuing the new one
    access, new_refresh = issue_tokens(db, user)
    return access, new_refresh


def get_user(db: Session, user_id: int) -> User | None:
    return db.get(User, user_id)


def user_exists(db: Session, user_id: int) -> bool:
    return db.get(User, user_id) is not None


# ---- admin-only user/dealer creation (minimal, gated by permission in router) ----


def create_user(
    db: Session,
    *,
    username: str,
    email: str,
    password: str,
    full_name: str | None,
    phone: str | None,
    role_names: list[str],
    warehouse_ids: list[int],
) -> User:
    if db.scalar(select(User).where(User.username == username)):
        raise ConflictError(f"username '{username}' already exists")
    if db.scalar(select(User).where(User.email == email)):
        raise ConflictError(f"email '{email}' already exists")

    user = User(
        username=username,
        email=email,
        password_hash=hash_password(password),
        full_name=full_name,
        phone=phone,
        status=UserStatus.ACTIVE.value,
    )
    db.add(user)
    db.flush()  # assigns user.user_id

    if role_names:
        roles = db.scalars(select(Role).where(Role.name.in_(role_names))).all()
        found = {r.name for r in roles}
        missing = set(role_names) - found
        if missing:
            raise NotFoundError(f"unknown role(s): {sorted(missing)}")
        for role in roles:
            db.add(UserRole(user_id=user.user_id, role_id=role.role_id))

    for wh_id in warehouse_ids:
        db.add(UserWarehouseAccess(user_id=user.user_id, warehouse_id=wh_id))

    db.commit()
    db.refresh(user)
    return user


def list_user_roles(db: Session, user_id: int) -> list[str]:
    return list(
        db.execute(
            select(Role.name)
            .join(UserRole, UserRole.role_id == Role.role_id)
            .where(UserRole.user_id == user_id)
        )
        .scalars()
        .all()
    )


# ---- dealers (needed by the order module for validation) ----


def get_dealer(db: Session, dealer_id: int) -> Dealer | None:
    return db.get(Dealer, dealer_id)


def dealer_exists(db: Session, dealer_id: int) -> bool:
    dealer = db.get(Dealer, dealer_id)
    return dealer is not None and dealer.status == DealerStatus.ACTIVE.value


def create_dealer(
    db: Session,
    *,
    dealer_code: str,
    name: str,
    email: str | None,
    phone: str | None,
    town: str | None,
    address: str | None,
    gstin: str | None,
) -> Dealer:
    if db.scalar(select(Dealer).where(Dealer.dealer_code == dealer_code)):
        raise ConflictError(f"dealer_code '{dealer_code}' already exists")
    dealer = Dealer(
        dealer_code=dealer_code,
        name=name,
        email=email,
        phone=phone,
        town=town,
        address=address,
        gstin=gstin,
        status=DealerStatus.ACTIVE.value,
    )
    db.add(dealer)
    db.commit()
    db.refresh(dealer)
    return dealer


def list_dealers(db: Session, limit: int = 100, offset: int = 0) -> list[Dealer]:
    return list(
        db.scalars(
            select(Dealer)
            .where(Dealer.status == DealerStatus.ACTIVE.value)
            .order_by(Dealer.name)
            .limit(limit)
            .offset(offset)
        ).all()
    )
