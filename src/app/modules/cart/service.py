
from math import ceil

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.cart import repository
from app.modules.cart.schemas import (
    CartItemCreate,
    CartItemResponse,
    CartItemUpdate,
    CartResponse,
    CartSellerGroupResponse,
)


async def get_or_create_cart(
    db: AsyncSession,
    buyer_id: int,
):
    cart = await repository.get_cart_by_buyer(db, buyer_id)

    if cart is None:
        cart = await repository.create_cart(db, buyer_id)

    return cart


async def add_to_cart(
    db: AsyncSession,
    buyer_id: int,
    item_data: CartItemCreate,
):
    product_details = await repository.get_product_for_cart(
        db,
        item_data.product_id,
    )

    if product_details is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product not found.",
        )

    product, seller, category, domain = product_details

    if (
        not product.is_active
        or not seller.is_active
        or not category.is_active
        or not domain.is_active
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This product is currently unavailable.",
        )

    if item_data.quantity < product.minimum_order_quantity:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Minimum order quantity is {product.minimum_order_quantity}.",
        )

    cart = await get_or_create_cart(db, buyer_id)

    existing_item = await repository.get_cart_item(
        db,
        cart.id,
        product.id,
    )

    new_quantity = item_data.quantity

    if existing_item:
        new_quantity += existing_item.quantity

    if (
        product.available_stock is not None
        and new_quantity > product.available_stock
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Only {product.available_stock} units are available.",
        )

    if existing_item:
        await repository.update_cart_item(
            db,
            existing_item,
            new_quantity,
        )
    else:
        await repository.create_cart_item(
            db,
            cart.id,
            product.id,
            new_quantity,
        )

    await repository.update_cart_timestamp(db, cart)

    return {
        "message": "Product added to cart successfully."
    }


async def list_cart(
    db: AsyncSession,
    buyer_id: int,
):
    cart = await get_or_create_cart(db, buyer_id)

    rows = await repository.get_cart_items(db, cart.id)

    items = []
    seller_groups = {}

    total_amount = 0.0
    has_unpriced_product = False
    total_quantity = 0.0

    for cart_item, product, seller in rows:
        primary_image = next(
            (
                image.image_url
                for image in product.images
                if image.is_primary
            ),
            None,
        )

        line_total = None

        if product.price is not None:
            line_total = round(
                product.price * cart_item.quantity,
                2,
            )
            total_amount += line_total
        else:
            has_unpriced_product = True

        item = CartItemResponse(
            id=cart_item.id,
            product_id=product.id,
            product_name=product.name,
            product_image=primary_image,
            seller_id=seller.id,
            seller_name=seller.business_name,
            quantity=cart_item.quantity,
            minimum_order_quantity=product.minimum_order_quantity,
            available_stock=product.available_stock,
            unit=product.unit,
            unit_price=product.price,
            line_total=line_total,
            created_at=cart_item.created_at,
            updated_at=cart_item.updated_at,
        )

        items.append(item)
        total_quantity += cart_item.quantity

        if seller.id not in seller_groups:
            seller_groups[seller.id] = {
                "seller_name": seller.business_name,
                "items": [],
                "subtotal": 0.0,
                "has_unpriced_product": False,
            }

        group = seller_groups[seller.id]
        group["items"].append(item)

        if line_total is None:
            group["has_unpriced_product"] = True
        else:
            group["subtotal"] += line_total

    formatted_groups = []

    for seller_id, group in seller_groups.items():
        formatted_groups.append(
            CartSellerGroupResponse(
                seller_id=seller_id,
                seller_name=group["seller_name"],
                items=group["items"],
                subtotal=(
                    None
                    if group["has_unpriced_product"]
                    else round(group["subtotal"], 2)
                ),
            )
        )

    return CartResponse(
        cart_id=cart.id,
        items=items,
        seller_groups=formatted_groups,
        total_items=len(items),
        total_quantity=round(total_quantity, 3),
        total_amount=(
            None
            if has_unpriced_product
            else round(total_amount, 2)
        ),
        updated_at=cart.updated_at,
    )


async def update_cart_item(
    db: AsyncSession,
    buyer_id: int,
    item_id: int,
    item_data: CartItemUpdate,
):
    cart = await repository.get_cart_by_buyer(db, buyer_id)

    if cart is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Cart not found.",
        )

    cart_item = await repository.get_cart_item_by_id(
        db,
        cart.id,
        item_id,
    )

    if cart_item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Cart item not found.",
        )

    product_details = await repository.get_product_for_cart(
        db,
        cart_item.product_id,
    )

    if product_details is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Product is no longer available.",
        )

    product, seller, category, domain = product_details

    if (
        not product.is_active
        or not seller.is_active
        or not category.is_active
        or not domain.is_active
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This product is currently unavailable.",
        )

    quantity = item_data.quantity

    if quantity < product.minimum_order_quantity:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Minimum order quantity is {product.minimum_order_quantity}.",
        )

    if (
        product.available_stock is not None
        and quantity > product.available_stock
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Only {product.available_stock} units are available.",
        )

    await repository.update_cart_item(
        db,
        cart_item,
        quantity,
    )

    await repository.update_cart_timestamp(db, cart)

    return {"message": "Cart item updated successfully."}


async def remove_cart_item(
    db: AsyncSession,
    buyer_id: int,
    item_id: int,
):
    cart = await repository.get_cart_by_buyer(db, buyer_id)

    if cart is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Cart not found.",
        )

    cart_item = await repository.get_cart_item_by_id(
        db,
        cart.id,
        item_id,
    )

    if cart_item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Cart item not found.",
        )

    await repository.delete_cart_item(db, cart_item)
    await repository.update_cart_timestamp(db, cart)

    return {"message": "Cart item removed successfully."}


async def clear_buyer_cart(
    db: AsyncSession,
    buyer_id: int,
):
    cart = await repository.get_cart_by_buyer(db, buyer_id)

    if cart is None:
        return {"message": "Cart is already empty."}

    await repository.clear_cart(db, cart.id)
    await repository.update_cart_timestamp(db, cart)

    return {"message": "Cart cleared successfully."}
