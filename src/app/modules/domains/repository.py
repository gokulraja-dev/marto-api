from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.domains.models import Domain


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
        select(Domain).where(Domain.id == domain_id)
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
        select(Domain).order_by(Domain.id)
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
