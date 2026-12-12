
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.modules.addresses.models import AddressType


class AddressCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    phone: str = Field(min_length=7, max_length=20)

    address_line_1: str = Field(min_length=3, max_length=255)
    address_line_2: str | None = Field(default=None, max_length=255)

    city: str = Field(min_length=2, max_length=100)
    state: str = Field(min_length=2, max_length=100)
    country: str = Field(min_length=2, max_length=100)
    postal_code: str = Field(min_length=3, max_length=20)

    landmark: str | None = Field(default=None, max_length=255)

    address_type: AddressType = AddressType.HOME


class AddressUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    phone: str | None = Field(default=None, min_length=7, max_length=20)

    address_line_1: str | None = Field(default=None, min_length=3, max_length=255)
    address_line_2: str | None = Field(default=None, max_length=255)

    city: str | None = Field(default=None, min_length=2, max_length=100)
    state: str | None = Field(default=None, min_length=2, max_length=100)
    country: str | None = Field(default=None, min_length=2, max_length=100)
    postal_code: str | None = Field(default=None, min_length=3, max_length=20)

    landmark: str | None = Field(default=None, max_length=255)

    address_type: AddressType | None = None


class AddressResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    phone: str

    address_line_1: str
    address_line_2: str | None

    city: str
    state: str
    country: str
    postal_code: str

    landmark: str | None
    address_type: AddressType
    is_default: bool

    created_at: datetime
    updated_at: datetime
