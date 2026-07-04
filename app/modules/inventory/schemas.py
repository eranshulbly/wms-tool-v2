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
