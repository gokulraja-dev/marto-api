
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.products.models import Product, ProductImage


async def create_product(
    db: AsyncSession,
    **kwargs,
) -> Product:
    product = Product(**kwargs)

    db.add(product)
    await db.commit()
    await db.refresh(product)

    return product


async def get_product_by_id(
    db: AsyncSession,
    product_id: int,
) -> Product | None:
    result = await db.execute(
        select(Product).where(Product.id == product_id)
    )
    return result.scalar_one_or_none()


async def get_product_by_slug(
    db: AsyncSession,
    seller_id: int,
    slug: str,
) -> Product | None:
    result = await db.execute(
        select(Product).where(
            Product.seller_id == seller_id,
            Product.slug == slug,
        )
    )
    return result.scalar_one_or_none()


async def get_seller_products(
    db: AsyncSession,
    seller_id: int,
) -> list[Product]:
    result = await db.execute(
        select(Product)
        .where(Product.seller_id == seller_id)
        .order_by(Product.id.desc())
    )
    return list(result.scalars().all())


async def update_product(
    db: AsyncSession,
    product: Product,
    stock_adjustment: float | None = None,
    **kwargs,
) -> Product | None:

    values = kwargs.copy()

    statement = update(Product).where(
        Product.id == product.id,
        Product.seller_id == product.seller_id,
    )

    if stock_adjustment is not None:
        statement = statement.where(
            Product.available_stock.is_not(None),
            (
                Product.available_stock + stock_adjustment
            ) >= Product.reserved_stock,
        )

        values["available_stock"] = (
            Product.available_stock + stock_adjustment
        )

    # No changes to apply.
    if not values:
        return product

    result = await db.execute(
        statement.values(**values)
    )

    if result.rowcount != 1:
        await db.rollback()
        return None

    await db.commit()
    await db.refresh(product)

    return product


async def delete_product(
    db: AsyncSession,
    product: Product,
) -> None:
    await db.delete(product)
    await db.commit()


async def create_product_images(
    db: AsyncSession,
    product_id: int,
    images: list[dict],
) -> list[ProductImage]:
    product_images = [
        ProductImage(product_id=product_id, **image)
        for image in images
    ]

    db.add_all(product_images)
    await db.commit()

    result = await db.execute(
        select(ProductImage)
        .where(ProductImage.product_id == product_id)
        .order_by(ProductImage.display_order)
    )

    return list(result.scalars().all())


async def get_product_images(
    db: AsyncSession,
    product_id: int,
) -> list[ProductImage]:
    result = await db.execute(
        select(ProductImage)
        .where(ProductImage.product_id == product_id)
        .order_by(ProductImage.display_order)
    )

    return list(result.scalars().all())


async def get_product_image_by_id(
    db: AsyncSession,
    product_id: int,
    image_id: int,
) -> ProductImage | None:
    result = await db.execute(
        select(ProductImage).where(
            ProductImage.id == image_id,
            ProductImage.product_id == product_id,
        )
    )

    return result.scalar_one_or_none()


async def delete_product_image(
    db: AsyncSession,
    image: ProductImage,
) -> None:
    await db.delete(image)
    await db.commit()

async def set_primary_product_image(db, product_id: int, image_id: int):
    await db.execute(
        update(ProductImage)
        .where(ProductImage.product_id == product_id)
        .values(is_primary=False)
    )

    await db.execute(
        update(ProductImage)
        .where(
            ProductImage.id == image_id,
            ProductImage.product_id == product_id,
        )
        .values(is_primary=True)
    )

    await db.commit()

    return await get_product_image_by_id(db, product_id, image_id)