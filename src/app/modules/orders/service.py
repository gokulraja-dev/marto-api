
from functools import wraps
from math import ceil, isfinite
from secrets import token_hex
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy.exc import OperationalError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.orders import repository
from app.modules.users.models import UserRole
from app.modules.orders.models import OrderStatus
from app.modules.orders.schemas import (
    OrderCheckoutCreate,
    OrderCheckoutResponse,
    OrderListResponse,
)
from app.modules.conversations import repository as conversation_repository
from app.modules.notifications import service as notification_service


def _busy_when_locked(func):
    """
    Order actions run in one transaction that the function rolls back itself.
    If concurrent writers exhaust SQLite's busy timeout, nothing was committed;
    report a retryable 503 instead of leaking the database error.
    """

    @wraps(func)
    async def wrapper(*args, **kwargs):
        try:
            return await func(*args, **kwargs)
        except OperationalError as exc:
            if "database is locked" not in str(exc):
                raise

            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="The order service is busy. Please try again in a moment.",
                headers={"Retry-After": "1"},
            )

    return wrapper


async def checkout(
    db: AsyncSession,
    buyer_id: int,
    checkout_data: OrderCheckoutCreate,
):
    order_ids = []

    try:
        # 1. Validate delivery address ownership.
        address = await repository.get_buyer_address(
            db,
            buyer_id,
            checkout_data.address_id,
        )

        if address is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Delivery address not found.",
            )

        # 2. Retrieve buyer cart.
        cart = await repository.get_buyer_cart(
            db,
            buyer_id,
        )

        if cart is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Your cart is empty.",
            )

        # 3. Retrieve cart items with product and seller details.
        checkout_items = await repository.get_checkout_items(
            db,
            cart.id,
        )

        if not checkout_items:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Your cart is empty.",
            )

        # 4. Validate products and group items by seller.
        seller_groups = {}

        for cart_item, product, seller, category, domain in checkout_items:

            if (
                not product.is_active
                or not seller.is_active
                or not category.is_active
                or not domain.is_active
            ):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=(
                        f"Product '{product.name}' is currently unavailable."
                    ),
                )

            # Same rule the cart enforces when items are added or updated.
            if cart_item.quantity < product.minimum_order_quantity:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=(
                        f"Minimum order quantity for "
                        f"'{product.name}' is "
                        f"{product.minimum_order_quantity}."
                    ),
                )

            # available_stock = NULL means inventory is untracked (see
            # repository.reserve_product_stock); there is nothing to validate.
            if product.available_stock is not None:
                available_quantity = (
                    product.available_stock - product.reserved_stock
                )

                # Stock figures that cannot be trusted must not be sold.
                if (
                    not isfinite(available_quantity)
                    or product.reserved_stock < 0
                    or available_quantity < 0
                ):
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail=(
                            f"Inventory for '{product.name}' is currently "
                            f"unavailable."
                        ),
                    )

                if cart_item.quantity > available_quantity:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=(
                            f"Insufficient stock for '{product.name}'. "
                            f"Available stock: {available_quantity}."
                        ),
                    )

            if seller.id not in seller_groups:
                seller_groups[seller.id] = {
                    "seller": seller,
                    "items": [],
                }

            seller_groups[seller.id]["items"].append(
                (cart_item, product)
            )

        # 5. Claim the validated cart rows. This is the first write of the
        #    transaction: only one checkout can consume a given cart state, so
        #    a concurrent duplicate is rejected here, before any order exists.
        claimed = await repository.claim_cart_items(
            db,
            cart.id,
            [(item.id, item.quantity) for item, *_ in checkout_items],
        )

        if not claimed:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    "Your cart changed or was already checked out. "
                    "Please review your cart and try again."
                ),
            )

        # 6. Create one order for each seller.
        for seller_id, group in seller_groups.items():

            order_items_data = []
            total_amount = 0.0
            has_unpriced_product = False

            for cart_item, product in group["items"]:

                line_total = None

                if product.price is not None:
                    line_total = round(
                        product.price * cart_item.quantity,
                        2,
                    )
                    total_amount += line_total
                else:
                    has_unpriced_product = True

                order_items_data.append({
                    "product_id": product.id,
                    "product_name": product.name,
                    "unit": product.unit,
                    "quantity": cart_item.quantity,
                    "unit_price": product.price,
                    "line_total": line_total,
                })

            # 7. Generate a unique order reference.
            order_number = (
                f"MRTO-{datetime.now(timezone.utc):%Y%m%d}-"
                f"{token_hex(4).upper()}"
            )

            order_data = {
                "order_number": order_number,
                "buyer_id": buyer_id,
                "seller_id": seller_id,
                "address_id": address.id,

                # Delivery address snapshot.
                "delivery_full_name": address.full_name,
                "delivery_phone": address.phone,
                "delivery_address_line_1": address.address_line_1,
                "delivery_address_line_2": address.address_line_2,
                "delivery_city": address.city,
                "delivery_state": address.state,
                "delivery_country": address.country,
                "delivery_postal_code": address.postal_code,
                "delivery_landmark": address.landmark,

                "notes": checkout_data.notes,
                "status": OrderStatus.REQUESTED,
                "total_amount": (
                    None
                    if has_unpriced_product
                    else round(total_amount, 2)
                ),
            }

            order = await repository.create_order(
                db,
                order_data,
                order_items_data,
            )

            order_ids.append(order.id)

            await conversation_repository.create_conversation(
                db=db,
                order_id=order.id,
                buyer_id=buyer_id,
                seller_id=order.seller_id,
            )

            await notification_service.create_notification(
                db=db,
                user_id=group["seller"].user_id,
                title="New Order Received",
                message=(
                    f"You have received a new order "
                    f"({order.order_number}). Please review it."
                ),
                notification_type="NEW_ORDER",
                reference_id=order.id,
            )

        # 8. Commit the consumed cart and all orders together.
        await db.commit()

    except OperationalError as exc:
        # Concurrent writers can exhaust SQLite's busy timeout. Nothing was
        # committed, so the client can safely retry.
        await db.rollback()

        if "database is locked" not in str(exc):
            raise

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Checkout is busy. Please try again in a moment.",
            headers={"Retry-After": "1"},
        )

    except Exception:
        # Roll back all changes if any operation fails.
        await db.rollback()
        raise

    # 9. Retrieve committed orders with their items.
    created_orders = []

    for order_id in order_ids:
        order = await repository.get_order_by_id(
            db,
            order_id,
        )

        if order is not None:
            created_orders.append(order)

    return OrderCheckoutResponse(
        message="Orders created successfully.",
        orders=created_orders,
    )


async def list_buyer_orders(
    db: AsyncSession,
    buyer_id: int,
    page: int = 1,
    limit: int = 20,
):
    offset = (page - 1) * limit

    orders = await repository.get_buyer_orders(
        db,
        buyer_id,
        offset,
        limit,
    )

    total = await repository.count_buyer_orders(
        db,
        buyer_id,
    )

    return OrderListResponse(
        items=orders,
        total=total,
        page=page,
        limit=limit,
        total_pages=ceil(total / limit) if total else 0,
    )


async def list_seller_orders(
    db: AsyncSession,
    user_id: int,
    page: int = 1,
    limit: int = 20,
    status_filter: OrderStatus | None = None,
):
    seller = await repository.get_seller_by_user_id(
        db,
        user_id,
    )

    if seller is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Seller profile not found.",
        )

    offset = (page - 1) * limit

    orders = await repository.get_seller_orders(
        db,
        seller.id,
        offset,
        limit,
        status_filter,
    )

    total = await repository.count_seller_orders(
        db,
        seller.id,
        status_filter,
    )

    return OrderListResponse(
        items=orders,
        total=total,
        page=page,
        limit=limit,
        total_pages=ceil(total / limit) if total else 0,
    )


@_busy_when_locked
async def accept_order(
    db: AsyncSession,
    user_id: int,
    order_id: int,
):
    try:
        seller = await repository.get_seller_by_user_id(
            db,
            user_id,
        )

        if seller is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Seller profile not found.",
            )

        order = await repository.get_seller_order(
            db,
            seller.id,
            order_id,
        )

        if order is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Order not found.",
            )

        if order.status != OrderStatus.REQUESTED:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Only requested orders can be accepted.",
            )

        # 1. Atomically transition REQUESTED -> ACCEPTED. Only the request that
        #    wins this conditional update may reserve inventory.
        updated = await repository.transition_order_status(
            db,
            order.id,
            OrderStatus.REQUESTED,
            OrderStatus.ACCEPTED,
        )

        if not updated:
            raise HTTPException(
                status_code=409,
                detail="Order status has already changed.",
            )

        # 2. Reserve inventory for every order item, in the same transaction:
        #    any failure below rolls the status change back as well.
        for item in order.items:
            if item.product_id is None:
                raise HTTPException(
                    status_code=400,
                    detail=f"Product unavailable: {item.product_name}.",
                )

            reserved = await repository.reserve_product_stock(
                db,
                item.product_id,
                item.quantity,
            )

            if reserved is False:
                raise HTTPException(
                    status_code=400,
                    detail=f"Insufficient stock for {item.product_name}.",
                )

        # 3. Notify buyer.
        await notification_service.create_notification(
            db=db,
            user_id=order.buyer_id,
            title="Order Accepted",
            message=(
                f"Your order {order.order_number} "
                f"has been accepted by the seller."
            ),
            notification_type="ORDER_ACCEPTED",
            reference_id=order.id,
        )

        # 4. Commit everything together.
        await db.commit()

        return {
            "message": "Order accepted successfully."
        }

    except Exception:
        await db.rollback()
        raise


@_busy_when_locked
async def reject_order(
    db: AsyncSession,
    user_id: int,
    order_id: int,
):
    try:
        seller = await repository.get_seller_by_user_id(
            db,
            user_id,
        )

        if seller is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Seller profile not found.",
            )

        order = await repository.get_seller_order(
            db,
            seller.id,
            order_id,
        )

        if order is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Order not found.",
            )

        if order.status != OrderStatus.REQUESTED:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Only requested orders can be rejected.",
            )

        # Conditional on the expected status: if the buyer cancelled or another
        # request accepted/rejected the order meanwhile, this one loses.
        updated = await repository.transition_order_status(
            db,
            order.id,
            OrderStatus.REQUESTED,
            OrderStatus.REJECTED,
        )

        if not updated:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Order status has already changed. Rejection is not allowed.",
            )

        await notification_service.create_notification(
            db=db,
            user_id=order.buyer_id,
            title="Order Rejected",
            message=(
                f"Unfortunately, your order {order.order_number} "
                f"has been rejected by the seller."
            ),
            notification_type="ORDER_REJECTED",
            reference_id=order.id,
        )

        await db.commit()

        return {
            "message": "Order rejected successfully."
        }

    except Exception:
        await db.rollback()
        raise



@_busy_when_locked
async def cancel_order(
    db: AsyncSession,
    buyer_id: int,
    order_id: int,
):
    try:
        order = await repository.get_buyer_order(
            db,
            buyer_id,
            order_id,
        )

        if order is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Order not found.",
            )

        if order.status not in (
            OrderStatus.REQUESTED,
            OrderStatus.ACCEPTED,
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="This order cannot be cancelled.",
            )

        # Atomically claim the cancellation. The update is conditional on the
        # status that was validated above, so exactly one of several competing
        # requests (cancel, accept, dispatch, reject) can succeed.
        previous_status = order.status

        updated = await repository.transition_order_status(
            db,
            order.id,
            previous_status,
            OrderStatus.CANCELLED,
        )

        if not updated:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Order status has already changed. Cancellation is not allowed.",
            )

        # Only the winning request releases the reservation, in the same
        # transaction; any failure rolls the status change back too.
        if previous_status == OrderStatus.ACCEPTED:
            for item in order.items:
                if item.product_id is None:
                    continue

                released = await repository.release_product_stock(
                    db,
                    item.product_id,
                    item.quantity,
                )

                if not released:
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail=(
                            f"Unable to release reserved stock for "
                            f"'{item.product_name}'."
                        ),
                    )

        seller = await repository.get_seller_by_id(
            db,
            order.seller_id,
        )

        if seller is not None:
            await notification_service.create_notification(
                db=db,
                user_id=seller.user_id,
                title="Order Cancelled",
                message=(
                    f"Order {order.order_number} "
                    f"has been cancelled by the buyer."
                ),
                notification_type="ORDER_CANCELLED",
                reference_id=order.id,
            )

        await db.commit()

        return {
            "message": "Order cancelled successfully."
        }

    except Exception:
        await db.rollback()
        raise

@_busy_when_locked
async def dispatch_order(
    db: AsyncSession,
    user_id: int,
    order_id: int,
):
    try:
        seller = await repository.get_seller_by_user_id(db, user_id)

        if seller is None:
            raise HTTPException(
                status_code=404,
                detail="Seller profile not found.",
            )

        order = await repository.get_seller_order(
            db,
            seller.id,
            order_id,
        )

        if order is None:
            raise HTTPException(
                status_code=404,
                detail="Order not found.",
            )

        if order.status != OrderStatus.ACCEPTED:
            raise HTTPException(
                status_code=400,
                detail="Only accepted orders can be dispatched.",
            )

        updated = await repository.transition_order_status(
            db,
            order.id,
            OrderStatus.ACCEPTED,
            OrderStatus.DISPATCHED,
        )

        if not updated:
            raise HTTPException(
                status_code=409,
                detail="Order status has already changed. Dispatch is not allowed.",
            )

        await notification_service.create_notification(
            db=db,
            user_id=order.buyer_id,
            title="Order Dispatched",
            message=(
                f"Your order {order.order_number} "
                f"has been dispatched by the seller."
            ),
            notification_type="ORDER_DISPATCHED",
            reference_id=order.id,
        )

        await db.commit()

        return {"message": "Order marked as dispatched successfully."}

    except Exception:
        await db.rollback()
        raise

@_busy_when_locked
async def mark_order_delivered(
    db: AsyncSession,
    user_id: int,
    order_id: int,
):
    try:
        seller = await repository.get_seller_by_user_id(db, user_id)

        if seller is None:
            raise HTTPException(
                status_code=404,
                detail="Seller profile not found.",
            )

        order = await repository.get_seller_order(
            db,
            seller.id,
            order_id,
        )

        if order is None:
            raise HTTPException(
                status_code=404,
                detail="Order not found.",
            )

        if order.status != OrderStatus.DISPATCHED:
            raise HTTPException(
                status_code=400,
                detail="Only dispatched orders can be marked as delivered.",
            )

        updated = await repository.transition_order_status(
            db,
            order.id,
            OrderStatus.DISPATCHED,
            OrderStatus.DELIVERED,
        )

        if not updated:
            raise HTTPException(
                status_code=409,
                detail="Order status has already changed. Delivery confirmation is not allowed.",
            )

        await notification_service.create_notification(
            db=db,
            user_id=order.buyer_id,
            title="Order Delivered",
            message=(
                f"Your order {order.order_number} has been marked "
                f"as delivered. Please confirm receipt."
            ),
            notification_type="ORDER_DELIVERED",
            reference_id=order.id,
        )

        await db.commit()

        return {"message": "Order marked as delivered successfully."}

    except Exception:
        await db.rollback()
        raise

@_busy_when_locked
async def confirm_order_receipt(
    db: AsyncSession,
    buyer_id: int,
    order_id: int,
):
    try:
        order = await repository.get_buyer_order(
            db,
            buyer_id,
            order_id,
        )

        if order is None:
            raise HTTPException(
                status_code=404,
                detail="Order not found.",
            )

        if order.status != OrderStatus.DELIVERED:
            raise HTTPException(
                status_code=400,
                detail="Only delivered orders can be completed.",
            )

        # 1. Atomically transition DELIVERED -> COMPLETED.
        updated = await repository.transition_order_status(
            db,
            order.id,
            OrderStatus.DELIVERED,
            OrderStatus.COMPLETED,
        )

        if not updated:
            raise HTTPException(
                status_code=409,
                detail="Order status has already changed. Receipt confirmation is not allowed.",
            )

        # 2. Finalize inventory exactly once, only by the request that won the
        #    status transition. Any failure rolls back the status change too.
        for item in order.items:
            if item.product_id is None:
                continue

            completed = await repository.complete_product_stock(
                db,
                item.product_id,
                item.quantity,
            )

            if not completed:
                raise HTTPException(
                    status_code=409,
                    detail=f"Unable to finalize stock for {item.product_name}.",
                )

        # 3. Notify seller.
        seller = await repository.get_seller_by_id(
            db,
            order.seller_id,
        )

        if seller is not None:
            await notification_service.create_notification(
                db=db,
                user_id=seller.user_id,
                title="Order Completed",
                message=(
                    f"The buyer has confirmed receipt of "
                    f"order {order.order_number}."
                ),
                notification_type="ORDER_COMPLETED",
                reference_id=order.id,
            )

        # 4. Commit everything together.
        await db.commit()

        return {"message": "Order completed successfully."}

    except Exception:
        await db.rollback()
        raise

async def get_order_details(
    db: AsyncSession,
    user_id: int,
    user_role: UserRole,
    order_id: int,
):
    order = await repository.get_order_details(
        db,
        order_id,
    )

    if order is None:
        raise HTTPException(
            status_code=404,
            detail="Order not found.",
        )

    if user_role == UserRole.BUYER:
        if order.buyer_id != user_id:
            raise HTTPException(
                status_code=404,
                detail="Order not found.",
            )

    elif user_role == UserRole.SELLER:
        seller = await repository.get_seller_by_user_id(
            db,
            user_id,
        )

        if seller is None or order.seller_id != seller.id:
            raise HTTPException(
                status_code=404,
                detail="Order not found.",
            )

    else:
        raise HTTPException(
            status_code=403,
            detail="You are not authorized to access this order.",
        )

    return order