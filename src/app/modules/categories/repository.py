
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.categories.models import Category


async def create_category(
    db: AsyncSession,
    **kwargs,
) -> Category:
    category = Category(**kwargs)

    db.add(category)
    await db.commit()
    await db.refresh(category)

    return category


async def get_category_by_id(
    db: AsyncSession,
    category_id: int,
) -> Category | None:
    result = await db.execute(
        select(Category).where(Category.id == category_id)
    )
    return result.scalar_one_or_none()


async def get_category_by_slug(
    db: AsyncSession,
    seller_id: int,
    domain_id: int,
    slug: str,
) -> Category | None:
    result = await db.execute(
        select(Category).where(
            Category.seller_id == seller_id,
            Category.domain_id == domain_id,
            Category.slug == slug,
        )
    )
    return result.scalar_one_or_none()


async def get_seller_categories(
    db: AsyncSession,
    seller_id: int,
) -> list[Category]:
    result = await db.execute(
        select(Category)
        .where(Category.seller_id == seller_id)
        .order_by(Category.id.desc())
    )
    return list(result.scalars().all())


async def update_category(
    db: AsyncSession,
    category: Category,
    **kwargs,
) -> Category:
    for key, value in kwargs.items():
        setattr(category, key, value)

    await db.commit()
    await db.refresh(category)

    return category


async def delete_category(
    db: AsyncSession,
    category: Category,
) -> None:
    await db.delete(category)
    await db.commit()
