
from datetime import datetime, timezone

from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.cart.models import Cart, CartItem
from app.modules.products.models import Product
from app.modules.products.models import ProductImage
from app.modules.sellers.models import Seller
from app.modules.categories.models import Category
from app.modules.domains.models import Domain


async def get_cart_by_buyer(
    db: AsyncSession,
    buyer_id: int,
):
    result = await db.execute(
        select(Cart).where(Cart.buyer_id == buyer_id)
    )
    return result.scalar_one_or_none()


async def create_cart(
    db: AsyncSession,
    buyer_id: int,
):
    cart = Cart(buyer_id=buyer_id)

    db.add(cart)
    await db.commit()
    await db.refresh(cart)

    return cart


async def get_cart_item(
    db: AsyncSession,
    cart_id: int,
    product_id: int,
):
    result = await db.execute(
        select(CartItem).where(
            CartItem.cart_id == cart_id,
            CartItem.product_id == product_id,
        )
    )
    return result.scalar_one_or_none()


async def get_cart_item_by_id(
    db: AsyncSession,
    cart_id: int,
    item_id: int,
):
    result = await db.execute(
        select(CartItem).where(
            CartItem.id == item_id,
            CartItem.cart_id == cart_id,
        )
    )
    return result.scalar_one_or_none()


async def get_cart_items(
    db: AsyncSession,
    cart_id: int,
):
    result = await db.execute(
        select(CartItem, Product, Seller)
        .join(Product, CartItem.product_id == Product.id)
        .join(Seller, Product.seller_id == Seller.id)
        .options(selectinload(Product.images))
        .where(CartItem.cart_id == cart_id)
        .order_by(CartItem.created_at.desc())
    )

    return result.all()


async def create_cart_item(
    db: AsyncSession,
    cart_id: int,
    product_id: int,
    quantity: float,
):
    cart_item = CartItem(
        cart_id=cart_id,
        product_id=product_id,
        quantity=quantity,
    )

    db.add(cart_item)
    await db.commit()
    await db.refresh(cart_item)

    return cart_item


async def update_cart_item(
    db: AsyncSession,
    cart_item: CartItem,
    quantity: float,
):
    cart_item.quantity = quantity

    await db.commit()
    await db.refresh(cart_item)

    return cart_item


async def delete_cart_item(
    db: AsyncSession,
    cart_item: CartItem,
):
    await db.delete(cart_item)
    await db.commit()


async def clear_cart(
    db: AsyncSession,
    cart_id: int,
):
    await db.execute(
        delete(CartItem).where(CartItem.cart_id == cart_id)
    )
    await db.commit()


async def update_cart_timestamp(
    db: AsyncSession,
    cart: Cart,
):
    cart.updated_at = datetime.now(timezone.utc)

    await db.commit()
    await db.refresh(cart)

    return cart


async def get_product_by_id(
    db: AsyncSession,
    product_id: int,
):
    result = await db.execute(
        select(Product)
        .options(selectinload(Product.images))
        .where(Product.id == product_id)
    )
    return result.scalar_one_or_none()


async def get_product_for_cart(
    db: AsyncSession,
    product_id: int,
):
    result = await db.execute(
        select(Product, Seller, Category, Domain)
        .join(Seller, Product.seller_id == Seller.id)
        .join(Category, Product.category_id == Category.id)
        .join(Domain, Category.domain_id == Domain.id)
        .where(Product.id == product_id)
    )

    return result.one_or_none()
