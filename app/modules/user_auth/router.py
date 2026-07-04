from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.user_auth import service
from app.modules.user_auth.constants import PermissionCode
from app.modules.user_auth.dependencies import get_current_user, require_permission
from app.modules.user_auth.schemas import (
    CurrentUser,
    DealerCreateRequest,
    DealerResponse,
    LoginRequest,
    RefreshRequest,
    TokenResponse,
    UserCreateRequest,
    UserResponse,
)

router = APIRouter(prefix="/api/v1/auth", tags=["user-auth"])


@router.get("", summary="Module status")
def module_status() -> dict:
    return {"module": "user_auth", "status": "ok"}


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    try:
        access, refresh = service.login(db, payload.username, payload.password)
    except service.AuthError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, str(exc)) from exc
    return TokenResponse(access_token=access, refresh_token=refresh)


@router.post("/refresh", response_model=TokenResponse)
def refresh(payload: RefreshRequest, db: Session = Depends(get_db)) -> TokenResponse:
    try:
        access, refresh_token = service.refresh_access_token(db, payload.refresh_token)
    except service.AuthError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, str(exc)) from exc
    return TokenResponse(access_token=access, refresh_token=refresh_token)


@router.get("/me", response_model=CurrentUser)
def me(current_user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    return current_user


@router.post(
    "/users",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission(PermissionCode.USER_MANAGE.value))],
)
def create_user(payload: UserCreateRequest, db: Session = Depends(get_db)) -> UserResponse:
    try:
        user = service.create_user(
            db,
            username=payload.username,
            email=payload.email,
            password=payload.password,
            full_name=payload.full_name,
            phone=payload.phone,
            role_names=payload.role_names,
            warehouse_ids=payload.warehouse_ids,
        )
    except service.ConflictError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    except service.NotFoundError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return UserResponse(
        user_id=user.user_id,
        username=user.username,
        email=user.email,
        full_name=user.full_name,
        status=user.status,
        roles=service.list_user_roles(db, user.user_id),
        created_at=user.created_at,
    )


@router.post(
    "/dealers",
    response_model=DealerResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission(PermissionCode.DEALER_MANAGE.value))],
)
def create_dealer(payload: DealerCreateRequest, db: Session = Depends(get_db)) -> DealerResponse:
    try:
        dealer = service.create_dealer(db, **payload.model_dump())
    except service.ConflictError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    return DealerResponse.model_validate(dealer)


@router.get(
    "/dealers",
    response_model=list[DealerResponse],
    dependencies=[Depends(require_permission(PermissionCode.DEALER_READ.value))],
)
def list_dealers(db: Session = Depends(get_db)) -> list[DealerResponse]:
    return [DealerResponse.model_validate(d) for d in service.list_dealers(db)]
