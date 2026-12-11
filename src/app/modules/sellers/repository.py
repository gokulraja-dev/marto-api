
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.sellers.models import Seller, SellerImage


# Seller profile operations

async def create_seller(
    db: AsyncSession, **kwargs
) -> Seller:
    seller = Seller(**kwargs)

    db.add(seller)
    await db.commit()
    await db.refresh(seller)

    return await get_seller_by_id(db, seller.id)


async def get_seller_by_id(
    db: AsyncSession, seller_id: int
) -> Seller | None:
    result = await db.execute(
        select(Seller)
        .options(selectinload(Seller.images))
        .where(Seller.id == seller_id)
    )
    return result.scalar_one_or_none()


async def get_seller_by_user_id(
    db: AsyncSession, user_id: int
) -> Seller | None:
    result = await db.execute(
        select(Seller)
        .options(selectinload(Seller.images))
        .where(Seller.user_id == user_id)
    )
    return result.scalar_one_or_none()


async def get_seller_by_slug(
    db: AsyncSession, slug: str
) -> Seller | None:
    result = await db.execute(
        select(Seller)
        .options(selectinload(Seller.images))
        .where(Seller.slug == slug)
    )
    return result.scalar_one_or_none()


async def update_seller(
    db: AsyncSession, seller: Seller, **kwargs
) -> Seller:
    for key, value in kwargs.items():
        setattr(seller, key, value)

    await db.commit()
    await db.refresh(seller)

    return await get_seller_by_id(db, seller.id)


# Seller logo operations

async def update_seller_logo(
    db: AsyncSession, seller: Seller, logo_url: str | None
) -> Seller:
    seller.logo_url = logo_url

    await db.commit()
    await db.refresh(seller)

    return await get_seller_by_id(db, seller.id)


# Seller gallery operations

async def create_seller_images(
    db: AsyncSession,
    seller_id: int,
    images: list[dict],
) -> list[SellerImage]:
    seller_images = [
        SellerImage(seller_id=seller_id, **image)
        for image in images
    ]

    db.add_all(seller_images)
    await db.commit()

    return await get_seller_images(db, seller_id)


async def get_seller_images(
    db: AsyncSession, seller_id: int
) -> list[SellerImage]:
    result = await db.execute(
        select(SellerImage)
        .where(SellerImage.seller_id == seller_id)
        .order_by(SellerImage.display_order, SellerImage.id)
    )
    return list(result.scalars().all())


async def get_seller_image_by_id(
    db: AsyncSession,
    seller_id: int,
    image_id: int,
) -> SellerImage | None:
    result = await db.execute(
        select(SellerImage).where(
            SellerImage.id == image_id,
            SellerImage.seller_id == seller_id,
        )
    )
    return result.scalar_one_or_none()


async def delete_seller_image(
    db: AsyncSession, image: SellerImage
) -> None:
    await db.delete(image)
    await db.commit()
