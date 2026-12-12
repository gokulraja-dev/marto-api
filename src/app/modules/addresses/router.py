
from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.connection import get_db
from app.modules.addresses import service
from app.modules.addresses.schemas import (
    AddressCreate,
    AddressUpdate,
    AddressResponse,
)
from app.core.dependencies import get_current_user, require_roles
from app.modules.users.models import User, UserRole


router = APIRouter(
    prefix="/addresses",
    tags=["Addresses"],
    dependencies=[Depends(require_roles(UserRole.BUYER))],
)


@router.post("", response_model=AddressResponse, status_code=status.HTTP_201_CREATED)
async def create_address(
    address_data: AddressCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):  
    return await service.create_address(
        db,
        current_user.id,
        address_data,
    )


@router.get("", response_model=list[AddressResponse])
async def list_addresses(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await service.list_addresses(db, current_user.id)


@router.get("/{address_id}", response_model=AddressResponse)
async def get_address(
    address_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await service.get_address(
        db,
        current_user.id,
        address_id,
    )


@router.patch("/{address_id}", response_model=AddressResponse)
async def update_address(
    address_id: int,
    address_data: AddressUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await service.update_address(
        db,
        current_user.id,
        address_id,
        address_data,
    )


@router.delete("/{address_id}")
async def delete_address(
    address_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await service.delete_address(
        db,
        current_user.id,
        address_id,
    )


@router.patch("/{address_id}/default", response_model=AddressResponse)
async def set_default_address(
    address_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await service.set_default_address(
        db,
        current_user.id,
        address_id,
    )
