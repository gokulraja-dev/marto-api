from fastapi import APIRouter, Depends, status, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import require_roles
from app.database.connection import get_db
from app.modules.domains import service
from app.modules.domains.schemas import (
    DomainCreate,
    DomainUpdate,
    DomainResponse,
    DomainImageResponse
)
from app.modules.users.models import UserRole

# Router Initialization
router = APIRouter(
    prefix="/domains",
    tags=["Domains"],
    dependencies=[Depends(require_roles(UserRole.ADMIN))],
)

# Router to create new domain record
@router.post(
    "",
    response_model=DomainResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_domain(
    payload: DomainCreate,
    db: AsyncSession = Depends(get_db),
):
    return await service.create_domain(db, payload)


# Router to get all the domain entires
@router.get(
    "",
    response_model=list[DomainResponse],
)
async def get_domains(
    db: AsyncSession = Depends(get_db),
):
    return await service.get_domains(db)


# Router to get the given domain entry
@router.get(
    "/{domain_id}",
    response_model=DomainResponse,
)
async def get_domain(
    domain_id: int,
    db: AsyncSession = Depends(get_db),
):
    return await service.get_domain(db, domain_id)


# Router to update the given domain
@router.patch(
    "/{domain_id}",
    response_model=DomainResponse,
)
async def update_domain(
    domain_id: int,
    payload: DomainUpdate,
    db: AsyncSession = Depends(get_db),
):
    return await service.update_domain(db, domain_id, payload)


@router.post(
    "/{domain_id}/images",
    response_model=list[DomainImageResponse],
)
async def upload_domain_images(
    domain_id: int,
    files: list[UploadFile] = File(...),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_roles(UserRole.ADMIN)),
):
    return await service.upload_domain_images(db, domain_id, files)


@router.get(
    "/{domain_id}/images",
    response_model=list[DomainImageResponse],
)
async def get_domain_images(
    domain_id: int,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_roles(UserRole.ADMIN)),
):
    return await service.get_domain_images(db, domain_id)


@router.delete("/{domain_id}/images/{image_id}")
async def delete_domain_image(
    domain_id: int,
    image_id: int,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_roles(UserRole.ADMIN)),
):
    return await service.delete_domain_image(db, domain_id, image_id)


@router.patch(
    "/{domain_id}/images/{image_id}/primary",
    response_model=DomainImageResponse,
)
async def set_primary_domain_image(
    domain_id: int,
    image_id: int,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_roles(UserRole.ADMIN)),
):
    return await service.set_primary_domain_image(
        db, domain_id, image_id
    )
