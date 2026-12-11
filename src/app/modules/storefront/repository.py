from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.modules.sellers.models import Seller
from app.modules.categories.models import Category
from app.modules.domains.models import Domain
from app.modules.products.models import Product


async def get_public_seller_by_slug(db, slug: str):
    result = await db.execute(
        select(Seller)
        .where(
            Seller.slug == slug,
            Seller.is_active.is_(True),
            Seller.id.in_(
                select(Product.seller_id)
                .join(Category, Product.category_id == Category.id)
                .join(Domain, Category.domain_id == Domain.id)
                .where(
                    Product.is_active.is_(True),
                    Category.is_active.is_(True),
                    Domain.is_active.is_(True),
                )
            ),
        )
        .options(selectinload(Seller.images))
    )

    return result.scalar_one_or_none()


async def get_public_seller_categories(db, seller_id: int):
    result = await db.execute(
        select(Category)
        .join(Product, Product.category_id == Category.id)
        .join(Domain, Category.domain_id == Domain.id)
        .where(
            Category.seller_id == seller_id,
            Category.is_active.is_(True),
            Domain.is_active.is_(True),
            Product.is_active.is_(True),
        )
        .distinct()
        .order_by(Category.name)
    )

    return list(result.scalars().all())


async def get_public_seller_products(db, seller_id: int):
    result = await db.execute(
        select(Product)
        .join(Category, Product.category_id == Category.id)
        .join(Domain, Category.domain_id == Domain.id)
        .where(
            Product.seller_id == seller_id,
            Product.is_active.is_(True),
            Category.is_active.is_(True),
            Domain.is_active.is_(True),
        )
        .options(selectinload(Product.images))
        .order_by(Product.created_at.desc())
    )

    return list(result.scalars().all())