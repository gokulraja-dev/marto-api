
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.modules.orders.models import OrderStatus


class OrderCheckoutCreate(BaseModel):
    address_id: int = Field(gt=0)
    notes: str | None = Field(
        default=None,
        max_length=1000,
    )


class OrderItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int | None
    product_name: str
    unit: str
    quantity: float
    unit_price: float | None
    line_total: float | None
    created_at: datetime


class OrderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_number: str

    buyer_id: int
    seller_id: int

    address_id: int | None

    delivery_full_name: str
    delivery_phone: str
    delivery_address_line_1: str
    delivery_address_line_2: str | None
    delivery_city: str
    delivery_state: str
    delivery_country: str
    delivery_postal_code: str
    delivery_landmark: str | None

    notes: str | None

    status: OrderStatus
    total_amount: float | None

    items: list[OrderItemResponse]

    created_at: datetime
    updated_at: datetime


class OrderListResponse(BaseModel):
    items: list[OrderResponse]
    total: int
    page: int
    limit: int
    total_pages: int


class OrderCheckoutResponse(BaseModel):
    message: str
    orders: list[OrderResponse]


class OrderMessageResponse(BaseModel):
    message: str
