"""Pydantic request/response schemas for the inventory module."""

from datetime import datetime

from pydantic import BaseModel, Field


class WarehouseCreateRequest(BaseModel):
    code: str = Field(max_length=20)
    name: str = Field(max_length=255)
    address: str | None = None


class WarehouseResponse(BaseModel):
    warehouse_id: int
    code: str
    name: str
    address: str | None
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class ReceiveStockRequest(BaseModel):
    warehouse_id: int
    sku_id: int
    quantity: int = Field(gt=0, description="Units received (must be positive)")
    reference_type: str | None = Field(default=None, max_length=20)
    reference_id: int | None = None
    notes: str | None = None
    idempotency_key: str | None = Field(default=None, max_length=100)


class AdjustStockRequest(BaseModel):
    warehouse_id: int
    sku_id: int
    delta: int = Field(description="Signed change: +5 found, -3 damaged. Cannot go below 0.")
    notes: str | None = None
    idempotency_key: str | None = Field(default=None, max_length=100)


class StockResponse(BaseModel):
    stock_id: int
    warehouse_id: int
    sku_id: int
    quantity: int
    version: int
    updated_at: datetime

    model_config = {"from_attributes": True}


class InventoryTransactionResponse(BaseModel):
    transaction_id: int
    warehouse_id: int
    sku_id: int
    movement_type: str
    quantity_delta: int
    quantity_after: int
    reference_type: str | None
    reference_id: int | None
    created_by: int | None
    notes: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class PicklistItemResponse(BaseModel):
    picklist_item_id: int
    sku_id: int
    sku_code: str | None
    product_name: str | None
    quantity_to_pick: int
    quantity_picked: int
    status: str

    model_config = {"from_attributes": True}


class PicklistResponse(BaseModel):
    picklist_id: int
    order_id: int
    warehouse_id: int
    status: str
    notes: str | None
    completed_at: datetime | None
    created_at: datetime
    items: list[PicklistItemResponse] = []

    model_config = {"from_attributes": True}


class GeneratePicklistRequest(BaseModel):
    order_id: int


class PickLine(BaseModel):
    picklist_item_id: int
    quantity_picked: int = Field(ge=0)


class CompletePicklistRequest(BaseModel):
    # Any picklist item omitted is picked in full (quantity_to_pick).
    picks: list[PickLine] = Field(default_factory=list)
