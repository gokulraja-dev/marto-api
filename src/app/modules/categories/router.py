
from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.connection import get_db
from app.core.dependencies import require_roles
from app.modules.users.models import User, UserRole
from app.modules.categories import service
from app.modules.categories.schemas import (
    CategoryCreate,
    CategoryUpdate,
    CategoryResponse,
)


router = APIRouter(
    prefix="/categories",
    tags=["Categories"],
)


@router.post(
    "",
    response_model=CategoryResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_category(
    payload: CategoryCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SELLER)),
):
    return await service.create_category(
        db, current_user.id, payload
    )


@router.get(
    "/me",
    response_model=list[CategoryResponse],
)
async def get_my_categories(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SELLER)),
):
    return await service.get_my_categories(
        db, current_user.id
    )


@router.patch(
    "/{category_id}",
    response_model=CategoryResponse,
)
async def update_category(
    category_id: int,
    payload: CategoryUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SELLER)),
):
    return await service.update_category(
        db, current_user.id, category_id, payload
    )


@router.delete("/{category_id}")
async def delete_category(
    category_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SELLER)),
):
    return await service.delete_category(
        db, current_user.id, category_id
    )
