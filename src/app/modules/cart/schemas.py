
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator


class CartItemCreate(BaseModel):
    product_id: int = Field(gt=0)
    quantity: float = Field(gt=0)


class CartItemUpdate(BaseModel):
    quantity: float = Field(gt=0)


class CartItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    product_name: str
    product_image: str | None
    seller_id: int
    seller_name: str
    quantity: float
    minimum_order_quantity: float
    available_stock: float | None
    unit: str
    unit_price: float | None
    line_total: float | None
    created_at: datetime
    updated_at: datetime


class CartSellerGroupResponse(BaseModel):
    seller_id: int
    seller_name: str
    items: list[CartItemResponse]
    subtotal: float | None


class CartResponse(BaseModel):
    cart_id: int
    items: list[CartItemResponse]
    seller_groups: list[CartSellerGroupResponse]
    total_items: int
    total_quantity: float
    total_amount: float | None
    updated_at: datetime | None


class CartMessageResponse(BaseModel):
    message: str
