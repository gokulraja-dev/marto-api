
from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.connection import get_db
from app.core.dependencies import (
    get_current_user,
    require_roles,
)
from app.modules.users.models import User, UserRole
from app.modules.cart import service
from app.modules.cart.schemas import (
    CartItemCreate,
    CartItemUpdate,
    CartResponse,
    CartMessageResponse,
)


router = APIRouter(
    prefix="/cart",
    tags=["Cart"],
    dependencies=[
        Depends(require_roles(UserRole.BUYER))
    ],
)


@router.post(
    "/items",
    response_model=CartMessageResponse,
    status_code=status.HTTP_201_CREATED,
)
async def add_to_cart(
    item_data: CartItemCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await service.add_to_cart(
        db,
        current_user.id,
        item_data,
    )


@router.get(
    "",
    response_model=CartResponse,
)
async def get_cart(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await service.list_cart(
        db,
        current_user.id,
    )


@router.patch(
    "/items/{item_id}",
    response_model=CartMessageResponse,
)
async def update_cart_item(
    item_id: int,
    item_data: CartItemUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await service.update_cart_item(
        db,
        current_user.id,
        item_id,
        item_data,
    )


@router.delete(
    "/items/{item_id}",
    response_model=CartMessageResponse,
)
async def remove_cart_item(
    item_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await service.remove_cart_item(
        db,
        current_user.id,
        item_id,
    )


@router.delete(
    "",
    response_model=CartMessageResponse,
)
async def clear_cart(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await service.clear_buyer_cart(
        db,
        current_user.id,
    )
