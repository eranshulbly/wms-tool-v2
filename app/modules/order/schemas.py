"""Pydantic request/response schemas for the order module."""

from datetime import date, datetime

from pydantic import BaseModel, Field, field_validator


class OrderItemCreateRequest(BaseModel):
    sku_id: int
    quantity_requested: int = Field(gt=0)
    notes: str | None = None


class OrderCreateRequest(BaseModel):
    dealer_id: int
    warehouse_id: int | None = None
    expected_delivery_date: date | None = None
    notes: str | None = None
    items: list[OrderItemCreateRequest] = Field(min_length=1)

    @field_validator("items")
    @classmethod
    def _no_duplicate_skus(
        cls, items: list[OrderItemCreateRequest]
    ) -> list[OrderItemCreateRequest]:
        sku_ids = [i.sku_id for i in items]
        if len(sku_ids) != len(set(sku_ids)):
            raise ValueError("duplicate sku_id in order items")
        return items


class OrderItemResponse(BaseModel):
    order_item_id: int
    sku_id: int
    sku_code: str | None
    product_name: str | None
    uom: str | None
    quantity_requested: int
    quantity_fulfilled: int | None
    status: str

    model_config = {"from_attributes": True}


class OrderResponse(BaseModel):
    order_id: int
    order_number: str
    dealer_id: int
    created_by: int
    warehouse_id: int | None
    status: str
    approved_by: int | None
    approved_at: datetime | None
    rejection_reason: str | None
    notes: str | None
    submitted_at: datetime | None
    expected_delivery_date: date | None
    created_at: datetime
    items: list[OrderItemResponse] = []

    model_config = {"from_attributes": True}


class OrderListItem(BaseModel):
    """Lightweight row for GET /orders/list (no items, avoids N+1)."""

    order_id: int
    order_number: str
    dealer_id: int
    status: str
    warehouse_id: int | None
    created_at: datetime

    model_config = {"from_attributes": True}


class RejectOrderRequest(BaseModel):
    reason: str = Field(max_length=255)


class CancelOrderRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=255)
