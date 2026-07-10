"""Pydantic request/response schemas for the catalog module."""

from datetime import datetime

from pydantic import BaseModel, Field


class CategoryCreateRequest(BaseModel):
    name: str = Field(max_length=100)
    parent_id: int | None = None
    description: str | None = Field(default=None, max_length=255)


class CategoryResponse(BaseModel):
    category_id: int
    name: str
    parent_id: int | None
    description: str | None
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class SkuCreateRequest(BaseModel):
    sku_code: str = Field(max_length=100)
    name: str = Field(max_length=255)
    description: str | None = None
    nickname: str | None = Field(default=None, max_length=200)
    category_id: int | None = None
    uom: str | None = Field(default=None, max_length=20)
    size: str | None = Field(default=None, max_length=100)
    weight: float | None = None
    barcode: str | None = Field(default=None, max_length=100)
    hsn_code: str | None = Field(default=None, max_length=20)
    price: float | None = None


class SkuUpdateRequest(BaseModel):
    """All fields optional — only provided fields are changed. sku_code is
    immutable (other modules snapshot it), so it's intentionally not here."""

    name: str | None = Field(default=None, max_length=255)
    description: str | None = None
    nickname: str | None = Field(default=None, max_length=200)
    category_id: int | None = None
    uom: str | None = Field(default=None, max_length=20)
    size: str | None = Field(default=None, max_length=100)
    weight: float | None = None
    barcode: str | None = Field(default=None, max_length=100)
    hsn_code: str | None = Field(default=None, max_length=20)
    price: float | None = None
    is_active: bool | None = None


class SkuResponse(BaseModel):
    sku_id: int
    sku_code: str
    name: str
    description: str | None
    nickname: str | None
    category_id: int | None
    uom: str | None
    size: str | None
    weight: float | None
    barcode: str | None
    hsn_code: str | None
    price: float | None
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}
