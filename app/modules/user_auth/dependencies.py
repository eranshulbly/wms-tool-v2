"""FastAPI dependencies for authentication/authorization.

get_current_user: resolves the JWT bearer token into a CurrentUser.
require_permission(code): factory returning a dependency that 403s if the
current user lacks the permission.
"""

import jwt as pyjwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import decode_token
from app.modules.user_auth import service
from app.modules.user_auth.constants import UserStatus
from app.modules.user_auth.schemas import CurrentUser

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> CurrentUser:
    # auto_error=False + this explicit check ensures a missing header returns
    # 401 like an invalid/expired token, instead of HTTPBearer's default 403
    # (which conflates "not authenticated" with "authenticated but forbidden").
    if credentials is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not authenticated")
    try:
        payload = decode_token(credentials.credentials)
    except pyjwt.PyJWTError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token") from exc
    if payload.get("type") != "access":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid token type")

    user_id = int(payload["sub"])
    user = service.get_user(db, user_id)
    if user is None or user.status != UserStatus.ACTIVE.value:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Account not active")

    # Permissions come from the token (fixed until next login/refresh — fine at
    # this scale). Warehouse access is re-queried live so scoping changes take
    # effect immediately, since it gates which data rows a user can see.
    wh_ids, has_all = service.get_user_warehouse_ids(db, user_id)
    return CurrentUser(
        user_id=user_id,
        username=user.username,
        permissions=payload.get("perms", []),
        warehouse_ids=None if has_all else wh_ids,
        has_all_warehouses=has_all,
    )


def require_permission(code: str):
    def _dependency(current_user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if code not in current_user.permissions:
            raise HTTPException(status.HTTP_403_FORBIDDEN, f"Missing permission: {code}")
        return current_user

    return _dependency
