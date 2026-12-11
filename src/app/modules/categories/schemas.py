
from pydantic import BaseModel, Field, ConfigDict


class CategoryCreate(BaseModel):
    domain_id: int = Field(gt=0)
    name: str = Field(min_length=1, max_length=150)
    description: str | None = None


class CategoryUpdate(BaseModel):
    name: str | None = Field(
        default=None,
        min_length=1,
        max_length=150,
    )
    description: str | None = None
    is_active: bool | None = None


class CategoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    seller_id: int
    domain_id: int
    name: str
    slug: str
    description: str | None
    is_active: bool
