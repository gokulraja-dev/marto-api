
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.domains.models import Domain
from app.modules.sellers.models import Seller
from app.modules.categories.models import Category
from app.modules.products.models import Product

async def get_active_domains(db: AsyncSession):
    result = await db.execute(
        select(Domain)
        .options(selectinload(Domain.images))
        .where(Domain.is_active.is_(True))
        .order_by(Domain.name)
    )

    return result.scalars().all()

async def get_active_categories(db: AsyncSession):
    result = await db.execute(
        select(
            Category,
            Domain.name.label("domain_name"),
            Seller.business_name.label("seller_name"),
        )
        .join(Domain, Category.domain_id == Domain.id)
        .join(Seller, Category.seller_id == Seller.id)
        .join(Product, Product.category_id == Category.id)
        .where(
            Category.is_active.is_(True),
            Domain.is_active.is_(True),
            Seller.is_active.is_(True),
            Product.is_active.is_(True),
        )
        .distinct()
        .order_by(Category.name)
    )

    return result.all()

async def get_active_products(
    db: AsyncSession,
    search: str | None = None,
    domain_id: int | None = None,
    category_id: int | None = None,
    seller_id: int | None = None,
    min_price: float | None = None,
    max_price: float | None = None,
    page: int = 1,
    limit: int = 20,
):
    query = (
        select(
            Product,
            Seller.business_name.label("seller_name"),
            Category.name.label("category_name"),
            Domain.name.label("domain_name"),
            Domain.id.label("domain_id")
        )
        .join(Seller, Product.seller_id == Seller.id)
        .join(Category, Product.category_id == Category.id)
        .join(Domain, Category.domain_id == Domain.id)
        .options(
            selectinload(Product.images),
        )
        .where(
            Product.is_active.is_(True),
            Seller.is_active.is_(True),
            Category.is_active.is_(True),
            Domain.is_active.is_(True),
        )
    )

    if search:
        query = query.where(Product.name.ilike(f"%{search}%"))

    if domain_id is not None:
        query = query.where(Domain.id == domain_id)

    if category_id is not None:
        query = query.where(Category.id == category_id)

    if seller_id is not None:
        query = query.where(Seller.id == seller_id)

    if min_price is not None:
        query = query.where(Product.price >= min_price)

    if max_price is not None:
        query = query.where(Product.price <= max_price)

    query = query.order_by(Product.created_at.desc())
    query = query.offset((page - 1) * limit).limit(limit)

    result = await db.execute(query)

    return result.all()


async def get_active_product_by_id(db: AsyncSession, product_id: int):
    result = await db.execute(
        select(Product)
        .join(Category, Product.category_id == Category.id)
        .join(Seller, Product.seller_id == Seller.id)
        .join(Domain, Category.domain_id == Domain.id)
        .options(selectinload(Product.images))
        .where(
            Product.id == product_id,
            Product.is_active.is_(True),
            Category.is_active.is_(True),
            Seller.is_active.is_(True),
            Domain.is_active.is_(True),
        )
    )

    return result.scalar_one_or_none()


async def get_active_sellers(db: AsyncSession):
    result = await db.execute(
        select(
            Seller,
            func.count(Product.id).label("product_count"),
        )
        .join(Product, Product.seller_id == Seller.id)
        .join(Category, Product.category_id == Category.id)
        .join(Domain, Category.domain_id == Domain.id)
        .where(
            Seller.is_active.is_(True),
            Product.is_active.is_(True),
            Category.is_active.is_(True),
            Domain.is_active.is_(True),
        )
        .group_by(Seller.id)
        .order_by(Seller.business_name)
    )

    return result.all()


async def count_active_products(
    db: AsyncSession,
    search: str | None = None,
    domain_id: int | None = None,
    category_id: int | None = None,
    seller_id: int | None = None,
    min_price: float | None = None,
    max_price: float | None = None,
):
    query = (
        select(func.count(Product.id))
        .join(Seller, Product.seller_id == Seller.id)
        .join(Category, Product.category_id == Category.id)
        .join(Domain, Category.domain_id == Domain.id)
        .where(
            Product.is_active.is_(True),
            Seller.is_active.is_(True),
            Category.is_active.is_(True),
            Domain.is_active.is_(True),
        )
    )

    if search:
        query = query.where(Product.name.ilike(f"%{search}%"))

    if domain_id is not None:
        query = query.where(Domain.id == domain_id)

    if category_id is not None:
        query = query.where(Category.id == category_id)

    if seller_id is not None:
        query = query.where(Seller.id == seller_id)

    if min_price is not None:
        query = query.where(Product.price >= min_price)

    if max_price is not None:
        query = query.where(Product.price <= max_price)

    result = await db.execute(query)

    return result.scalar_one()
