from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class SellerCreate(BaseModel):
    business_name: str = Field(min_length=2, max_length=150)
    description: str | None = None
    phone: str | None = Field(default=None, max_length=20)
    email: EmailStr | None = None
    address: str | None = None
    city: str | None = Field(default=None, max_length=100)
    state: str | None = Field(default=None, max_length=100)
    country: str | None = Field(default=None, max_length=100)
    postal_code: str | None = Field(default=None, max_length=20)


class SellerUpdate(BaseModel):
    business_name: str | None = Field(
        default=None, min_length=2, max_length=150
    )
    description: str | None = None
    phone: str | None = Field(default=None, max_length=20)
    email: EmailStr | None = None
    address: str | None = None
    city: str | None = Field(default=None, max_length=100)
    state: str | None = Field(default=None, max_length=100)
    country: str | None = Field(default=None, max_length=100)
    postal_code: str | None = Field(default=None, max_length=20)


class SellerImageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    image_url: str
    caption: str | None
    display_order: int
    created_at: datetime


class SellerResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    business_name: str
    slug: str
    description: str | None
    logo_url: str | None
    phone: str | None
    email: EmailStr | None
    address: str | None
    city: str | None
    state: str | None
    country: str | None
    postal_code: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime
    images: list[SellerImageResponse] = Field(default_factory=list)
