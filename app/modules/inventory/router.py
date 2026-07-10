from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.inventory import service
from app.modules.inventory.schemas import (
    AdjustStockRequest,
    CompletePicklistRequest,
    GeneratePicklistRequest,
    InventoryTransactionResponse,
    PicklistResponse,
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


# ---- picklists (order fulfilment) ----


@router.get(
    "/picklists",
    response_model=list[PicklistResponse],
    dependencies=[Depends(require_permission(PermissionCode.INVENTORY_READ.value))],
)
def list_picklists(
    warehouse_id: int | None = None,
    order_id: int | None = None,
    status: str | None = None,
    db: Session = Depends(get_db),
) -> list[PicklistResponse]:
    if order_id is not None:
        pl = service.get_picklist_for_order(db, order_id)
        return [PicklistResponse.model_validate(pl)] if pl else []
    return [
        PicklistResponse.model_validate(p)
        for p in service.list_picklists(db, warehouse_id=warehouse_id, status=status)
    ]


@router.get(
    "/picklists/{picklist_id}",
    response_model=PicklistResponse,
    dependencies=[Depends(require_permission(PermissionCode.INVENTORY_READ.value))],
)
def get_picklist(picklist_id: int, db: Session = Depends(get_db)) -> PicklistResponse:
    pl = service.get_picklist(db, picklist_id)
    if pl is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"picklist {picklist_id} not found")
    return PicklistResponse.model_validate(pl)


@router.post(
    "/picklists/generate",
    response_model=PicklistResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission(PermissionCode.INVENTORY_MOVE.value))],
)
def generate_picklist(
    payload: GeneratePicklistRequest, db: Session = Depends(get_db)
) -> PicklistResponse:
    # Read the order's items via the order module's public service (lazy import
    # to avoid a module-load cycle).
    from app.modules.order import service as order_service

    order = order_service.get_order(db, payload.order_id)
    if order is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"order {payload.order_id} not found")
    if order.warehouse_id is None:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "order has no warehouse; cannot generate a picklist"
        )
    pl = service.generate_picklist(
        db,
        order_id=order.order_id,
        warehouse_id=order.warehouse_id,
        items=[
            {
                "sku_id": it.sku_id,
                "quantity": it.quantity_requested,
                "sku_code": it.sku_code,
                "product_name": it.product_name,
            }
            for it in order.items
        ],
    )
    return PicklistResponse.model_validate(pl)


@router.post(
    "/picklists/{picklist_id}/complete",
    response_model=PicklistResponse,
    dependencies=[Depends(require_permission(PermissionCode.INVENTORY_PICK.value))],
)
def complete_picklist(
    picklist_id: int,
    payload: CompletePicklistRequest,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
) -> PicklistResponse:
    try:
        pl = service.complete_picklist(
            db,
            picklist_id=picklist_id,
            picks=[p.model_dump() for p in payload.picks],
            picked_by=current_user.user_id,
        )
    except service.NotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except service.ValidationError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    except service.InsufficientStock as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    return PicklistResponse.model_validate(pl)
