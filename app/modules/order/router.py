from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.order import service
from app.modules.order.schemas import (
    CancelOrderRequest,
    OrderCreateRequest,
    OrderListItem,
    OrderResponse,
    RejectOrderRequest,
)
from app.modules.user_auth.constants import PermissionCode
from app.modules.user_auth.dependencies import get_current_user, require_permission
from app.modules.user_auth.schemas import CurrentUser

router = APIRouter(prefix="/api/v1/orders", tags=["orders"])


@router.get("", summary="Module status")
def module_status() -> dict:
    return {"module": "order", "status": "ok"}


@router.post(
    "",
    response_model=OrderResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission(PermissionCode.ORDER_WRITE.value))],
)
def create_order(
    payload: OrderCreateRequest,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
) -> OrderResponse:
    try:
        order = service.create_order(
            db,
            dealer_id=payload.dealer_id,
            created_by=current_user.user_id,
            warehouse_id=payload.warehouse_id,
            expected_delivery_date=payload.expected_delivery_date,
            notes=payload.notes,
            items=[item.model_dump() for item in payload.items],
        )
    except service.ValidationError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return OrderResponse.model_validate(order)


@router.get(
    "/list",
    response_model=list[OrderListItem],
    dependencies=[Depends(require_permission(PermissionCode.ORDER_READ.value))],
)
def list_orders(
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
    status_filter: str | None = Query(default=None, alias="status"),
    dealer_id: int | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[OrderListItem]:
    scoped_ids = None if current_user.has_all_warehouses else current_user.warehouse_ids
    orders = service.list_orders(
        db,
        status=status_filter,
        dealer_id=dealer_id,
        warehouse_ids=scoped_ids,
        limit=limit,
        offset=offset,
    )
    return [OrderListItem.model_validate(o) for o in orders]


@router.get(
    "/{order_id}",
    response_model=OrderResponse,
    dependencies=[Depends(require_permission(PermissionCode.ORDER_READ.value))],
)
def get_order(order_id: int, db: Session = Depends(get_db)) -> OrderResponse:
    order = service.get_order(db, order_id)
    if order is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"order {order_id} not found")
    return OrderResponse.model_validate(order)


@router.post(
    "/{order_id}/approve",
    response_model=OrderResponse,
    dependencies=[Depends(require_permission(PermissionCode.ORDER_WRITE.value))],
)
def approve_order(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
) -> OrderResponse:
    try:
        order = service.approve_order(db, order_id, approved_by=current_user.user_id)
    except service.NotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except service.InvalidTransitionError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    return OrderResponse.model_validate(order)


@router.post(
    "/{order_id}/reject",
    response_model=OrderResponse,
    dependencies=[Depends(require_permission(PermissionCode.ORDER_WRITE.value))],
)
def reject_order(
    order_id: int,
    payload: RejectOrderRequest,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
) -> OrderResponse:
    try:
        order = service.reject_order(
            db, order_id, rejected_by=current_user.user_id, reason=payload.reason
        )
    except service.NotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except service.InvalidTransitionError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    return OrderResponse.model_validate(order)


@router.post(
    "/{order_id}/cancel",
    response_model=OrderResponse,
    dependencies=[Depends(require_permission(PermissionCode.ORDER_WRITE.value))],
)
def cancel_order(
    order_id: int,
    payload: CancelOrderRequest,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
) -> OrderResponse:
    try:
        order = service.cancel_order(
            db, order_id, cancelled_by=current_user.user_id, reason=payload.reason
        )
    except service.NotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except service.InvalidTransitionError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    return OrderResponse.model_validate(order)
