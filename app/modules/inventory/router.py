from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.inventory import service
from app.modules.inventory.schemas import (
    AdjustStockRequest,
    InventoryTransactionResponse,
    ReceiveStockRequest,
    StockResponse,
    WarehouseCreateRequest,
    WarehouseResponse,
)
from app.modules.user_auth.constants import PermissionCode
from app.modules.user_auth.dependencies import get_current_user, require_permission
from app.modules.user_auth.schemas import CurrentUser

router = APIRouter(prefix="/api/v1/inventory", tags=["inventory"])


@router.get("", summary="Module status")
def module_status() -> dict:
    return {"module": "inventory", "status": "ok"}


# ---- warehouses ----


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


# ---- stock ----


@router.get(
    "/stock",
    response_model=list[StockResponse],
    dependencies=[Depends(require_permission(PermissionCode.INVENTORY_READ.value))],
)
def list_stock(
    warehouse_id: int | None = None,
    limit: int = 200,
    offset: int = 0,
    db: Session = Depends(get_db),
) -> list[StockResponse]:
    return [
        StockResponse.model_validate(s)
        for s in service.list_stock(db, warehouse_id=warehouse_id, limit=limit, offset=offset)
    ]


@router.get(
    "/stock/{warehouse_id}/{sku_id}",
    response_model=StockResponse,
    dependencies=[Depends(require_permission(PermissionCode.INVENTORY_READ.value))],
)
def get_stock(warehouse_id: int, sku_id: int, db: Session = Depends(get_db)) -> StockResponse:
    stock = service.get_stock(db, warehouse_id, sku_id)
    if stock is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            f"no stock record for warehouse {warehouse_id}, sku {sku_id}",
        )
    return StockResponse.model_validate(stock)


@router.post(
    "/stock/receive",
    response_model=InventoryTransactionResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission(PermissionCode.INVENTORY_MOVE.value))],
)
def receive_stock(
    payload: ReceiveStockRequest,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
) -> InventoryTransactionResponse:
    try:
        txn = service.receive_stock(
            db, created_by=current_user.user_id, **payload.model_dump()
        )
    except service.ValidationError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return InventoryTransactionResponse.model_validate(txn)


@router.post(
    "/stock/adjust",
    response_model=InventoryTransactionResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission(PermissionCode.INVENTORY_MOVE.value))],
)
def adjust_stock(
    payload: AdjustStockRequest,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
) -> InventoryTransactionResponse:
    try:
        txn = service.adjust_stock(
            db, created_by=current_user.user_id, **payload.model_dump()
        )
    except service.ValidationError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    except service.InsufficientStock as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    return InventoryTransactionResponse.model_validate(txn)


@router.get(
    "/transactions",
    response_model=list[InventoryTransactionResponse],
    dependencies=[Depends(require_permission(PermissionCode.INVENTORY_READ.value))],
)
def list_transactions(
    warehouse_id: int | None = None,
    sku_id: int | None = None,
    limit: int = 100,
    offset: int = 0,
    db: Session = Depends(get_db),
) -> list[InventoryTransactionResponse]:
    return [
        InventoryTransactionResponse.model_validate(t)
        for t in service.list_transactions(
            db, warehouse_id=warehouse_id, sku_id=sku_id, limit=limit, offset=offset
        )
    ]
