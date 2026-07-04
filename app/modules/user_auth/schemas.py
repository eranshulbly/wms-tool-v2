"""Pydantic request/response schemas for the user_auth module."""

from datetime import datetime

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class RefreshRequest(BaseModel):
    refresh_token: str


class CurrentUser(BaseModel):
    """Resolved principal attached to a request via the auth dependency."""

    user_id: int
    username: str
    permissions: list[str]
    warehouse_ids: list[int] | None = None  # None means warehouse:all
    has_all_warehouses: bool = False


class UserCreateRequest(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    email: str = Field(max_length=255)
    password: str = Field(min_length=8)
    full_name: str | None = None
    phone: str | None = None
    role_names: list[str] = Field(default_factory=list)
    warehouse_ids: list[int] = Field(default_factory=list)


class UserResponse(BaseModel):
    user_id: int
    username: str
    email: str
    full_name: str | None
    status: str
    roles: list[str]
    created_at: datetime

    model_config = {"from_attributes": True}


class DealerCreateRequest(BaseModel):
    dealer_code: str = Field(max_length=50)
    name: str = Field(max_length=255)
    email: str | None = None
    phone: str | None = None
    town: str | None = None
    address: str | None = None
    gstin: str | None = None


class DealerResponse(BaseModel):
    dealer_id: int
    dealer_code: str
    name: str
    email: str | None
    phone: str | None
    town: str | None
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}
