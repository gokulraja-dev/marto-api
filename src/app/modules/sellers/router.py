from fastapi import APIRouter, Depends, File, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import require_roles
from app.database.connection import get_db
from app.modules.sellers import service
from app.modules.sellers.schemas import (
    SellerCreate,
    SellerUpdate,
    SellerResponse,
    SellerImageResponse
)
from app.modules.users.models import User, UserRole

# Router initialization
router = APIRouter(
    prefix="/sellers",
    tags=["Sellers"],
)


@router.post(
    "/profile",
    response_model=SellerResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_seller_profile(
    payload: SellerCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SELLER)),
):
    return await service.create_seller(
        db, current_user.id, payload
    )


@router.get(
    "/me",
    response_model=SellerResponse,
)
async def get_my_profile(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SELLER)),
):
    return await service.get_my_seller(db, current_user.id)


@router.patch(
    "/me",
    response_model=SellerResponse,
)
async def update_my_profile(
    payload: SellerUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SELLER)),
):
    return await service.update_seller(
        db, current_user.id, payload
    )


@router.post(
    "/me/logo",
    response_model=SellerResponse,
)
async def upload_my_logo(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SELLER)),
):
    return await service.upload_seller_logo(
        db, current_user.id, file
    )


@router.delete(
    "/me/logo",
    response_model=SellerResponse,
)
async def delete_my_logo(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SELLER)),
):
    return await service.delete_seller_logo(
        db, current_user.id
    )


@router.post(
    "/me/images",
    response_model=list[SellerImageResponse],
    status_code=status.HTTP_201_CREATED,
)
async def upload_my_images(
    files: list[UploadFile] = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SELLER)),
):
    return await service.upload_seller_images(
        db,
        current_user.id,
        files,
    )


@router.get(
    "/me/images",
    response_model=list[SellerImageResponse],
)
async def get_my_images(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SELLER)),
):
    return await service.get_my_seller_images(
        db,
        current_user.id,
    )



@router.delete("/me/images/{image_id}")
async def delete_my_image(
    image_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SELLER)),
):
    return await service.delete_seller_image(
        db,
        current_user.id,
        image_id,
    )
