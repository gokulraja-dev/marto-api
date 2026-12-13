
from pydantic import BaseModel, ConfigDict


class DiscoveryDomainResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    slug: str
    description: str | None
    primary_image: str | None = None


class DiscoveryCategoryResponse(BaseModel):
    id: int
    name: str
    slug: str
    description: str | None
    domain_id: int
    domain_name: str
    seller_id: int
    seller_name: str


class DiscoveryProductResponse(BaseModel):
    id: int
    name: str
    slug: str
    description: str | None
    price: float | None
    unit: str | None
    minimum_order_quantity: float
    available_stock: float | None
    seller_id: int
    seller_name: str
    category_id: int
    category_name: str
    domain_id: int
    domain_name: str
    primary_image: str | None = None

class DiscoveryProductImageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    image_url: str
    caption: str | None
    display_order: int
    is_primary: bool


class DiscoveryProductDetailResponse(DiscoveryProductResponse):
    images: list[DiscoveryProductImageResponse] = []


class DiscoverySellerResponse(BaseModel):
    id: int
    business_name: str
    slug: str
    description: str | None
    logo_url: str | None
    city: str | None
    state: str | None
    country: str | None
    product_count: int


class DiscoveryProductListResponse(BaseModel):
    items: list[DiscoveryProductResponse]
    total: int
    page: int
    limit: int
    total_pages: int
