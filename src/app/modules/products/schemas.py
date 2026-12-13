
from pydantic import BaseModel, ConfigDict, Field, field_validator


class ProductCreate(BaseModel):
    category_id: int = Field(gt=0)
    name: str = Field(min_length=1, max_length=200)
    description: str | None = None
    price: float | None = Field(default=None, gt=0)
    unit: str = Field(min_length=1, max_length=30)
    minimum_order_quantity: float = Field(default=1, gt=0)
    available_stock: float | None = Field(default=None, ge=0)


class ProductUpdate(BaseModel):
    category_id: int | None = Field(default=None, gt=0)
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    price: float | None = Field(default=None, gt=0)
    unit: str | None = Field(default=None, min_length=1, max_length=30)
    minimum_order_quantity: float | None = Field(default=None, gt=0)

    stock_adjustment: float | None = Field(
        default=None,
        allow_inf_nan=False,
    )

    is_active: bool | None = None

    @field_validator("stock_adjustment")
    @classmethod
    def stock_adjustment_must_not_be_zero(cls, value: float | None) -> float | None:
        # Pydantic has no `ne` constraint; a zero adjustment is meaningless, so reject it.
        if value == 0:
            raise ValueError("Stock adjustment must not be zero")
        return value


class ProductResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    seller_id: int
    category_id: int
    name: str
    slug: str
    description: str | None
    price: float | None
    unit: str
    minimum_order_quantity: float
    available_stock: float | None
    reserved_stock: float
    is_active: bool


class ProductImageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    image_url: str
    caption: str | None
    display_order: int
    is_primary: bool
