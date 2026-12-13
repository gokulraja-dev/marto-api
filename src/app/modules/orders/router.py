
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.connection import get_db
from app.core.dependencies import (
    get_current_user,
    require_roles,
)
from app.modules.orders.models import OrderStatus
from app.modules.users.models import User, UserRole
from app.modules.orders import service
from app.modules.orders.schemas import (
    OrderCheckoutCreate,
    OrderCheckoutResponse,
    OrderListResponse,
    OrderMessageResponse,
    OrderResponse
)


router = APIRouter(
    prefix="/orders",
    tags=["Orders"],
)


@router.post(
    "/checkout",
    response_model=OrderCheckoutResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_roles(UserRole.BUYER))],
)
async def checkout(
    checkout_data: OrderCheckoutCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await service.checkout(
        db,
        current_user.id,
        checkout_data,
    )


@router.get(
    "/buyer",
    response_model=OrderListResponse,
    dependencies=[Depends(require_roles(UserRole.BUYER))],
)
async def get_buyer_orders(
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await service.list_buyer_orders(
        db,
        current_user.id,
        page,
        limit,
    )


@router.get(
    "/seller",
    response_model=OrderListResponse,
    dependencies=[Depends(require_roles(UserRole.SELLER))],
)
async def get_seller_orders(
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    order_status: OrderStatus | None = Query(default=None, alias="status"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await service.list_seller_orders(
        db,
        current_user.id,
        page,
        limit,
        order_status,
    )


@router.patch(
    "/seller/{order_id}/accept",
    response_model=OrderMessageResponse,
    dependencies=[Depends(require_roles(UserRole.SELLER))],
)
async def accept_order(
    order_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await service.accept_order(
        db,
        current_user.id,
        order_id,
    )


@router.patch(
    "/seller/{order_id}/reject",
    response_model=OrderMessageResponse,
    dependencies=[Depends(require_roles(UserRole.SELLER))],
)
async def reject_order(
    order_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await service.reject_order(
        db,
        current_user.id,
        order_id,
    )


@router.patch(
    "/buyer/{order_id}/cancel",
    response_model=OrderMessageResponse,
    dependencies=[Depends(require_roles(UserRole.BUYER))],
)
async def cancel_order(
    order_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await service.cancel_order(
        db,
        current_user.id,
        order_id,
    )


@router.patch(
    "/seller/{order_id}/dispatch",
    response_model=OrderMessageResponse,
    dependencies=[Depends(require_roles(UserRole.SELLER))],
)
async def dispatch_order(
    order_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await service.dispatch_order(
        db,
        current_user.id,
        order_id,
    )


@router.patch(
    "/seller/{order_id}/delivered",
    response_model=OrderMessageResponse,
    dependencies=[Depends(require_roles(UserRole.SELLER))],
)
async def mark_order_delivered(
    order_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await service.mark_order_delivered(
        db,
        current_user.id,
        order_id,
    )

@router.patch(
    "/buyer/{order_id}/confirm-receipt",
    response_model=OrderMessageResponse,
    dependencies=[Depends(require_roles(UserRole.BUYER))],
)
async def confirm_order_receipt(
    order_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await service.confirm_order_receipt(
        db,
        current_user.id,
        order_id,
    )

@router.get(
    "/{order_id}",
    response_model=OrderResponse,
)
async def get_order_details(
    order_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await service.get_order_details(
        db=db,
        user_id=current_user.id,
        user_role=current_user.role,
        order_id=order_id,
    )