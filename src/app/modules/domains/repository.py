from sqlalchemy import select, func, update
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.domains.models import Domain, DomainImage


async def create_domain(db: AsyncSession, **kwargs) -> Domain:
    domain = Domain(**kwargs)

    db.add(domain)
    await db.commit()
    await db.refresh(domain)

    return domain


async def get_domain_by_id(
    db: AsyncSession, domain_id: int
) -> Domain | None:
    result = await db.execute(
        select(Domain).where(Domain.id == domain_id).options(selectinload(Domain.images))
    )
    return result.scalar_one_or_none()


async def get_domain_by_name(
    db: AsyncSession, name: str
) -> Domain | None:
    result = await db.execute(
        select(Domain).where(
            func.lower(Domain.name) == name.lower()
        )
    )
    return result.scalar_one_or_none()


async def get_domain_by_slug(
    db: AsyncSession, slug: str
) -> Domain | None:
    result = await db.execute(
        select(Domain).where(Domain.slug == slug)
    )
    return result.scalar_one_or_none()


async def get_all_domains(db: AsyncSession) -> list[Domain]:
    result = await db.execute(
        select(Domain).order_by(Domain.id).options(selectinload(Domain.images))
    )
    return list(result.scalars().all())


async def update_domain(
    db: AsyncSession, domain: Domain, **kwargs
) -> Domain:
    for key, value in kwargs.items():
        setattr(domain, key, value)

    await db.commit()
    await db.refresh(domain)

    return domain

async def create_domain_images(db, domain_id: int, images: list[dict]):
    domain_images = [
        DomainImage(domain_id=domain_id, **image)
        for image in images
    ]

    db.add_all(domain_images)
    await db.commit()

    for image in domain_images:
        await db.refresh(image)

    return domain_images


async def get_domain_images(db, domain_id: int):
    result = await db.execute(
        select(DomainImage)
        .where(DomainImage.domain_id == domain_id)
        .order_by(DomainImage.display_order)
    )

    return list(result.scalars().all())


async def get_domain_image_by_id(db, domain_id: int, image_id: int):
    result = await db.execute(
        select(DomainImage).where(
            DomainImage.id == image_id,
            DomainImage.domain_id == domain_id,
        )
    )

    return result.scalar_one_or_none()


async def delete_domain_image(db, image):
    await db.delete(image)
    await db.commit()

async def set_primary_domain_image(
    db,
    domain_id: int,
    image_id: int,
):
    await db.execute(
        update(DomainImage)
        .where(DomainImage.domain_id == domain_id)
        .values(is_primary=False)
    )

    await db.execute(
        update(DomainImage)
        .where(
            DomainImage.id == image_id,
            DomainImage.domain_id == domain_id,
        )
        .values(is_primary=True)
    )

    await db.commit()

    return await get_domain_image_by_id(
        db, domain_id, image_id
    )