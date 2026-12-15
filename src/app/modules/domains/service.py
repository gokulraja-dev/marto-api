import re
import unicodedata

from fastapi import HTTPException, status, UploadFile
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.utils import storage
from app.modules.domains import repository
from app.modules.domains.schemas import DomainCreate, DomainUpdate, DomainResponse

# Method to generate the domain slug
def generate_slug(name: str) -> str:
    value = unicodedata.normalize("NFKD", name)
    value = value.encode("ascii", "ignore").decode("ascii")
    value = re.sub(r"[^a-zA-Z0-9]+", "-", value)

    return value.strip("-").lower()


def format_domain_response(domain):
    primary_image = next(
        (image for image in domain.images if image.is_primary),
        None,
    )

    return DomainResponse(
        id=domain.id,
        name=domain.name,
        slug=domain.slug,
        description=domain.description,
        is_active=domain.is_active,
        primary_image=primary_image.image_url if primary_image else None,
        created_at=domain.created_at,
        updated_at=domain.updated_at,
    )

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

    return format_domain_response(domain)


# Method to get all the domains
async def get_domains(db: AsyncSession):
    domains = await repository.get_all_domains(db)

    return [
        format_domain_response(domain)
        for domain in domains
    ]


# Method to update the given domain
async def update_domain(
    db: AsyncSession,
    domain_id: int,
    payload: DomainUpdate,
):
    # The ORM record, not the formatted response: the repository commits and refreshes it.
    domain = await repository.get_domain_by_id(db, domain_id)

    if not domain:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Domain not found",
        )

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
        await repository.update_domain(
            db, domain, **updates
        )
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Domain name or slug already exists",
        )

    return await get_domain(db, domain_id)

async def upload_domain_images(
    db: AsyncSession,
    domain_id: int,
    files: list[UploadFile],
):
    domain = await repository.get_domain_by_id(db, domain_id)

    if not domain:
        raise HTTPException(404, "Domain not found")

    if not files:
        raise HTTPException(400, "At least one image is required")

    existing_images = await repository.get_domain_images(db, domain_id)

    if len(existing_images) + len(files) > 10:
        raise HTTPException(400, "Maximum 10 images are allowed per domain")

    saved_urls = []
    image_data = []

    try:
        for index, file in enumerate(files):
            image_url = await storage.save_uploaded_image(
                file, domain_id, "domains"
            )

            saved_urls.append(image_url)

            image_data.append({
                "image_url": image_url,
                "display_order": len(existing_images) + index,
                "is_primary": not existing_images and index == 0,
            })

        return await repository.create_domain_images(
            db, domain_id, image_data
        )

    except Exception:
        for image_url in saved_urls:
            await storage.delete_stored_image(image_url)
        raise

async def get_domain_images(db: AsyncSession, domain_id: int):
    domain = await repository.get_domain_by_id(db, domain_id)

    if not domain:
        raise HTTPException(404, "Domain not found")

    return await repository.get_domain_images(db, domain_id)

async def delete_domain_image(
    db: AsyncSession,
    domain_id: int,
    image_id: int,
):
    image = await repository.get_domain_image_by_id(
        db, domain_id, image_id
    )

    if not image:
        raise HTTPException(404, "Domain image not found")

    image_url = image.image_url

    await repository.delete_domain_image(db, image)
    await storage.delete_stored_image(image_url)

    return {"message": "Domain image deleted successfully"}

async def set_primary_domain_image(
    db: AsyncSession,
    domain_id: int,
    image_id: int,
):
    image = await repository.get_domain_image_by_id(
        db, domain_id, image_id
    )

    if not image:
        raise HTTPException(404, "Domain image not found")

    return await repository.set_primary_domain_image(
        db, domain_id, image_id
    )