from math import isfinite
from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.addresses.models import Address
from app.modules.cart.models import Cart, CartItem
from app.modules.categories.models import Category
from app.modules.domains.models import Domain
from app.modules.orders.models import Order, OrderItem, OrderStatus
from app.modules.products.models import Product
from app.modules.sellers.models import Seller


# --------------------------------------------------
# Address and Cart
# --------------------------------------------------

async def get_buyer_address(
    db: AsyncSession,
    buyer_id: int,
    address_id: int,
):
    result = await db.execute(
        select(Address).where(
            Address.id == address_id,
            Address.buyer_id == buyer_id,
        )
    )

    return result.scalar_one_or_none()


async def get_buyer_cart(
    db: AsyncSession,
    buyer_id: int,
):
    result = await db.execute(
        select(Cart).where(Cart.buyer_id == buyer_id)
    )

    return result.scalar_one_or_none()


async def get_checkout_items(
    db: AsyncSession,
    cart_id: int,
):
    result = await db.execute(
        select(
            CartItem,
            Product,
            Seller,
            Category,
            Domain,
        )
        .join(Product, CartItem.product_id == Product.id)
        .join(Seller, Product.seller_id == Seller.id)
        .join(Category, Product.category_id == Category.id)
        .join(Domain, Category.domain_id == Domain.id)
        .where(CartItem.cart_id == cart_id)
        .order_by(CartItem.created_at)
    )

    return result.all()


async def claim_cart_items(
    db: AsyncSession,
    cart_id: int,
    items: list[tuple[int, float]],
):
    """
    Atomically consume exactly the cart rows (id, quantity) that checkout
    validated. This is the checkout's first write, so it takes the database
    write lock; a concurrent checkout (or cart edit) that already consumed or
    changed any of these rows makes the row count fall short.

    Returns True only if every row was consumed.
    """
    consumed = 0

    for item_id, quantity in items:
        result = await db.execute(
            delete(CartItem).where(
                CartItem.id == item_id,
                CartItem.cart_id == cart_id,
                CartItem.quantity == quantity,
            )
        )
        consumed += result.rowcount

    return consumed == len(items)


# --------------------------------------------------
# Order Creation
# --------------------------------------------------

async def create_order(
    db: AsyncSession,
    order_data: dict,
    items_data: list[dict],
):
    order = Order(**order_data)

    db.add(order)

    # Generate the order ID before creating its items.
    await db.flush()

    order_items = [
        OrderItem(
            order_id=order.id,
            **item_data,
        )
        for item_data in items_data
    ]

    db.add_all(order_items)

    await db.flush()

    return order


# --------------------------------------------------
# Order Retrieval
# --------------------------------------------------

async def get_order_by_id(
    db: AsyncSession,
    order_id: int,
):
    result = await db.execute(
        select(Order)
        .options(selectinload(Order.items))
        .where(Order.id == order_id)
    )

    return result.scalar_one_or_none()


async def get_order_by_number(
    db: AsyncSession,
    order_number: str,
):
    result = await db.execute(
        select(Order)
        .options(selectinload(Order.items))
        .where(Order.order_number == order_number)
    )

    return result.scalar_one_or_none()


async def get_buyer_orders(
    db: AsyncSession,
    buyer_id: int,
    offset: int,
    limit: int,
):
    result = await db.execute(
        select(Order)
        .options(selectinload(Order.items))
        .where(Order.buyer_id == buyer_id)
        .order_by(Order.created_at.desc())
        .offset(offset)
        .limit(limit)
    )

    return result.scalars().all()


async def count_buyer_orders(
    db: AsyncSession,
    buyer_id: int,
):
    result = await db.execute(
        select(func.count(Order.id)).where(
            Order.buyer_id == buyer_id
        )
    )

    return result.scalar_one()


async def get_seller_orders(
    db: AsyncSession,
    seller_id: int,
    offset: int,
    limit: int,
    status_filter: OrderStatus | None = None,
):
    query = (
        select(Order)
        .options(selectinload(Order.items))
        .where(Order.seller_id == seller_id)
    )

    if status_filter is not None:
        query = query.where(Order.status == status_filter)

    result = await db.execute(
        query.order_by(Order.created_at.desc())
        .offset(offset)
        .limit(limit)
    )

    return result.scalars().all()


async def count_seller_orders(
    db: AsyncSession,
    seller_id: int,
    status_filter: OrderStatus | None = None,
):
    query = select(func.count(Order.id)).where(
        Order.seller_id == seller_id
    )

    if status_filter is not None:
        query = query.where(Order.status == status_filter)

    result = await db.execute(query)

    return result.scalar_one()

async def get_seller_by_user_id(
    db: AsyncSession,
    user_id: int,
):
    result = await db.execute(
        select(Seller).where(Seller.user_id == user_id)
    )

    return result.scalar_one_or_none()


async def reserve_product_stock(
    db: AsyncSession,
    product_id: int,
    quantity: float,
):
    """
    Returns:
        True  - Stock successfully reserved.
        False - Product missing, invalid quantity, or insufficient stock.
        None  - Product exists but inventory is untracked.
    """

    if not isfinite(quantity) or quantity <= 0:
        return False

    result = await db.execute(
        select(
            Product.id.label("product_id"),
            Product.available_stock.label("available_stock"),
        ).where(Product.id == product_id)
    )

    product = result.one_or_none()

    if product is None:
        return False

    if product.available_stock is None:
        return None

    result = await db.execute(
        update(Product)
        .where(
            Product.id == product_id,
            Product.available_stock.is_not(None),
            Product.available_stock - Product.reserved_stock >= quantity,
        )
        .values(
            reserved_stock=Product.reserved_stock + quantity,
        )
    )

    return result.rowcount == 1



async def release_product_stock(
    db: AsyncSession,
    product_id: int,
    quantity: float,
):
    """
    Returns:
        True  - Reservation released or inventory is untracked.
        False - Product missing, invalid quantity, or reservation unavailable.
    """

    if not isfinite(quantity) or quantity <= 0:
        return False

    result = await db.execute(
        select(
            Product.id.label("product_id"),
            Product.available_stock.label("available_stock"),
        ).where(Product.id == product_id)
    )

    product = result.one_or_none()

    if product is None:
        return False

    if product.available_stock is None:
        return True

    result = await db.execute(
        update(Product)
        .where(
            Product.id == product_id,
            Product.available_stock.is_not(None),
            Product.reserved_stock >= quantity,
        )
        .values(
            reserved_stock=Product.reserved_stock - quantity,
        )
    )

    return result.rowcount == 1


async def complete_product_stock(
    db: AsyncSession,
    product_id: int,
    quantity: float,
):
    """
    Deducts completed order quantity from physical stock
    and releases the corresponding reservation.

    Returns:
        True  - Inventory successfully finalized or untracked.
        False - Product missing, invalid quantity, or insufficient stock.
    """

    if not isfinite(quantity) or quantity <= 0:
        return False

    result = await db.execute(
        select(
            Product.id.label("product_id"),
            Product.available_stock.label("available_stock"),
        ).where(Product.id == product_id)
    )

    product = result.one_or_none()

    if product is None:
        return False

    if product.available_stock is None:
        return True

    result = await db.execute(
        update(Product)
        .where(
            Product.id == product_id,
            Product.available_stock.is_not(None),
            Product.available_stock >= quantity,
            Product.reserved_stock >= quantity,
        )
        .values(
            available_stock=Product.available_stock - quantity,
            reserved_stock=Product.reserved_stock - quantity,
        )
    )

    return result.rowcount == 1



async def get_seller_order(
    db: AsyncSession,
    seller_id: int,
    order_id: int,
):
    result = await db.execute(
        select(Order)
        .options(selectinload(Order.items))
        .where(
            Order.id == order_id,
            Order.seller_id == seller_id,
        )
    )

    return result.scalar_one_or_none()


async def get_buyer_order(
    db: AsyncSession,
    buyer_id: int,
    order_id: int,
):
    result = await db.execute(
        select(Order)
        .options(selectinload(Order.items))
        .where(
            Order.id == order_id,
            Order.buyer_id == buyer_id,
        )
    )

    return result.scalar_one_or_none()

async def get_order_details(
    db: AsyncSession,
    order_id: int,
):
    result = await db.execute(
        select(Order)
        .options(
            selectinload(Order.items)
        )
        .where(Order.id == order_id)
    )

    return result.scalar_one_or_none()

async def get_seller_by_id(
    db: AsyncSession,
    seller_id: int,
):
    result = await db.execute(
        select(Seller).where(Seller.id == seller_id)
    )

    return result.scalar_one_or_none()

async def transition_order_status(
    db: AsyncSession,
    order_id: int,
    current_status: OrderStatus,
    new_status: OrderStatus,
):
    result = await db.execute(
        update(Order)
        .where(
            Order.id == order_id,
            Order.status == current_status,
        )
        .values(status=new_status)
    )

    await db.flush()

    return result.rowcount == 1