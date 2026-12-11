from pydantic import BaseModel, ConfigDict


class StorefrontImageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    image_url: str
    caption: str | None
    display_order: int


class StorefrontProductImageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    image_url: str
    display_order: int
    is_primary: bool


class StorefrontCategoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    slug: str
    description: str | None


class StorefrontProductResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    slug: str
    description: str | None
    price: float | None
    unit: str
    minimum_order_quantity: float
    images: list[StorefrontProductImageResponse] = []


class SellerStorefrontResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    business_name: str
    slug: str
    description: str | None
    logo_url: str | None
    city: str | None
    state: str | None
    country: str | None
    images: list[StorefrontImageResponse] = []
    categories: list[StorefrontCategoryResponse] = []
    products: list[StorefrontProductResponse] = []