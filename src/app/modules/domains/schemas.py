
from datetime import datetime

from pydantic import BaseModel, Field, ConfigDict


class DomainCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    description: str | None = None


class DomainUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=150)
    description: str | None = None
    is_active: bool | None = None


class DomainResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    slug: str
    description: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime
