
from fastapi import APIRouter, Depends, status, File, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.connection import get_db
from app.core.dependencies import require_roles
from app.modules.users.models import User, UserRole
from app.modules.products import service
from app.modules.products.schemas import (
    ProductCreate,
    ProductUpdate,
    ProductResponse,
    ProductImageResponse
)


router = APIRouter(
    prefix="/products",
    tags=["Products"],
)


@router.post(
    "",
    response_model=ProductResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_product(
    payload: ProductCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SELLER)),
):
    return await service.create_product(
        db, current_user.id, payload
    )


@router.get(
    "/me",
    response_model=list[ProductResponse],
)
async def get_my_products(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SELLER)),
):
    return await service.get_my_products(
        db, current_user.id
    )


@router.patch(
    "/{product_id}",
    response_model=ProductResponse,
)
async def update_product(
    product_id: int,
    payload: ProductUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SELLER)),
):
    return await service.update_product(
        db, current_user.id, product_id, payload
    )


@router.delete("/{product_id}")
async def delete_product(
    product_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SELLER)),
):
    return await service.delete_product(
        db, current_user.id, product_id
    )

@router.post(
    "/{product_id}/images",
    response_model=list[ProductImageResponse],
)
async def upload_product_images(
    product_id: int,
    files: list[UploadFile] = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SELLER)),
):
    return await service.upload_product_images(
        db, current_user.id, product_id, files
    )


@router.get(
    "/{product_id}/images",
    response_model=list[ProductImageResponse],
)
async def get_product_images(
    product_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SELLER)),
):
    return await service.get_product_images(
        db, current_user.id, product_id
    )


@router.delete("/{product_id}/images/{image_id}")
async def delete_product_image(
    product_id: int,
    image_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SELLER)),
):
    return await service.delete_product_image(
        db, current_user.id, product_id, image_id
    )


@router.patch(
    "/{product_id}/images/{image_id}/primary",
    response_model=ProductImageResponse,
)
async def set_primary_product_image(
    product_id: int,
    image_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SELLER)),
):
    return await service.set_primary_product_image(
        db, current_user.id, product_id, image_id
    )