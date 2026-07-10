from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.catalog import service
from app.modules.catalog.schemas import (
    CategoryCreateRequest,
    CategoryResponse,
    SkuCreateRequest,
    SkuResponse,
    SkuUpdateRequest,
)
from app.modules.user_auth.constants import PermissionCode
from app.modules.user_auth.dependencies import require_permission

router = APIRouter(prefix="/api/v1/catalog", tags=["catalog"])


@router.get("", summary="Module status")
def module_status() -> dict:
    return {"module": "catalog", "status": "ok"}


# ---- SKUs ----


@router.get(
    "/skus",
    response_model=list[SkuResponse],
    dependencies=[Depends(require_permission(PermissionCode.CATALOG_READ.value))],
)
def list_skus(
    active_only: bool = False,
    limit: int = 100,
    offset: int = 0,
    db: Session = Depends(get_db),
) -> list[SkuResponse]:
    return [
        SkuResponse.model_validate(s)
        for s in service.list_skus(db, active_only=active_only, limit=limit, offset=offset)
    ]


@router.get(
    "/skus/{sku_id}",
    response_model=SkuResponse,
    dependencies=[Depends(require_permission(PermissionCode.CATALOG_READ.value))],
)
def get_sku(sku_id: int, db: Session = Depends(get_db)) -> SkuResponse:
    sku = service.get_sku(db, sku_id)
    if sku is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"sku {sku_id} not found")
    return SkuResponse.model_validate(sku)


@router.post(
    "/skus",
    response_model=SkuResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission(PermissionCode.CATALOG_MANAGE.value))],
)
def create_sku(payload: SkuCreateRequest, db: Session = Depends(get_db)) -> SkuResponse:
    try:
        sku = service.create_sku(db, **payload.model_dump())
    except service.ConflictError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    except service.ValidationError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return SkuResponse.model_validate(sku)


@router.patch(
    "/skus/{sku_id}",
    response_model=SkuResponse,
    dependencies=[Depends(require_permission(PermissionCode.CATALOG_MANAGE.value))],
)
def update_sku(
    sku_id: int, payload: SkuUpdateRequest, db: Session = Depends(get_db)
) -> SkuResponse:
    try:
        sku = service.update_sku(db, sku_id, payload.model_dump(exclude_unset=True))
    except service.NotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except service.ConflictError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    except service.ValidationError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return SkuResponse.model_validate(sku)


# ---- Categories ----


@router.get(
    "/categories",
    response_model=list[CategoryResponse],
    dependencies=[Depends(require_permission(PermissionCode.CATALOG_READ.value))],
)
def list_categories(db: Session = Depends(get_db)) -> list[CategoryResponse]:
    return [CategoryResponse.model_validate(c) for c in service.list_categories(db)]


@router.post(
    "/categories",
    response_model=CategoryResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission(PermissionCode.CATALOG_MANAGE.value))],
)
def create_category(
    payload: CategoryCreateRequest, db: Session = Depends(get_db)
) -> CategoryResponse:
    try:
        category = service.create_category(db, **payload.model_dump())
    except service.ConflictError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    except service.ValidationError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return CategoryResponse.model_validate(category)
