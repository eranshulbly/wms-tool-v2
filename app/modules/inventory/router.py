from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.inventory import service
from app.modules.inventory.schemas import WarehouseCreateRequest, WarehouseResponse
from app.modules.user_auth.constants import PermissionCode
from app.modules.user_auth.dependencies import require_permission

router = APIRouter(prefix="/api/v1/inventory", tags=["inventory"])


@router.get("", summary="Module status")
def module_status() -> dict:
    return {"module": "inventory", "status": "ok"}


@router.get(
    "/warehouses",
    response_model=list[WarehouseResponse],
    dependencies=[Depends(require_permission(PermissionCode.INVENTORY_READ.value))],
)
def list_warehouses(db: Session = Depends(get_db)) -> list[WarehouseResponse]:
    return [WarehouseResponse.model_validate(w) for w in service.list_warehouses(db)]


@router.post(
    "/warehouses",
    response_model=WarehouseResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission(PermissionCode.WAREHOUSE_ALL.value))],
)
def create_warehouse(
    payload: WarehouseCreateRequest, db: Session = Depends(get_db)
) -> WarehouseResponse:
    try:
        wh = service.create_warehouse(db, **payload.model_dump())
    except service.ConflictError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    return WarehouseResponse.model_validate(wh)
