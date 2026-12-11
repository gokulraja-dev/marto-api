import re
import unicodedata

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.domains import repository
from app.modules.domains.schemas import DomainCreate, DomainUpdate

# Method to generate the domain slug
def generate_slug(name: str) -> str:
    value = unicodedata.normalize("NFKD", name)
    value = value.encode("ascii", "ignore").decode("ascii")
    value = re.sub(r"[^a-zA-Z0-9]+", "-", value)

    return value.strip("-").lower()


# Mehtod to create a domain
async def create_domain(
    db: AsyncSession, payload: DomainCreate
):
    name = payload.name.strip()

    if not name:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Domain name cannot be empty",
        )

    existing_domain = await repository.get_domain_by_name(db, name)

    if existing_domain:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Domain already exists",
        )

    slug = generate_slug(name)

    if not slug:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Unable to generate a valid domain slug",
        )

    existing_slug = await repository.get_domain_by_slug(db, slug)

    if existing_slug:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Domain slug already exists",
        )

    try:
        return await repository.create_domain(
            db,
            name=name,
            slug=slug,
            description=payload.description,
        )
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Domain name or slug already exists",
        )


# Method get single domain by domain id
async def get_domain(db: AsyncSession, domain_id: int):
    domain = await repository.get_domain_by_id(db, domain_id)

    if not domain:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Domain not found",
        )

    return domain


# Method to get all the domains
async def get_domains(db: AsyncSession):
    return await repository.get_all_domains(db)


# Method to update the given domain
async def update_domain(
    db: AsyncSession,
    domain_id: int,
    payload: DomainUpdate,
):
    domain = await get_domain(db, domain_id)

    updates = payload.model_dump(exclude_unset=True)

    if not updates:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No fields provided for update",
        )

    if "name" in updates:
        if updates["name"] is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Domain name cannot be null",
            )

        name = updates["name"].strip()

        if not name:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Domain name cannot be empty",
            )

        existing_domain = await repository.get_domain_by_name(db, name)

        if existing_domain and existing_domain.id != domain.id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Domain name already exists",
            )

        slug = generate_slug(name)

        if not slug:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Unable to generate a valid domain slug",
            )

        existing_slug = await repository.get_domain_by_slug(db, slug)

        if existing_slug and existing_slug.id != domain.id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Domain slug already exists",
            )

        updates["name"] = name
        updates["slug"] = slug

    if "is_active" in updates and updates["is_active"] is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="is_active cannot be null",
        )

    try:
        return await repository.update_domain(
            db, domain, **updates
        )
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Domain name or slug already exists",
        )
