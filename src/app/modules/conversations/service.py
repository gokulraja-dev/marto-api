
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.conversations import repository
from app.modules.conversations.schemas import MessageCreate
from app.modules.orders import repository as order_repository
from app.modules.users.models import UserRole
from app.modules.notifications import service as notification_service


async def get_or_create_conversation(
    db: AsyncSession,
    order_id: int,
    user_id: int,
    user_role: UserRole,
):
    order = await order_repository.get_order_details(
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
        seller = await order_repository.get_seller_by_user_id(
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
            detail="You are not authorized to access this conversation.",
        )

    conversation = await repository.get_conversation_by_order(
        db,
        order_id,
    )

    if conversation is None:
        conversation = await repository.create_conversation(
            db,
            order.id,
            order.buyer_id,
            order.seller_id,
        )
        await db.flush()

    return conversation


async def send_message(
    db: AsyncSession,
    order_id: int,
    user_id: int,
    user_role: UserRole,
    message_data: MessageCreate,
):
    try:

        message = message_data.message.strip()

        if not message:
            raise HTTPException(
                status_code=400,
                detail="Message cannot be empty.",
            )

        conversation = await get_or_create_conversation(
            db,
            order_id,
            user_id,
            user_role,
        )

        new_message = await repository.create_message(
            db,
            conversation.id,
            user_id,
            message_data.message.strip(),
        )

        if not message_data.message.strip():
            raise HTTPException(
                status_code=400,
                detail="Message cannot be empty.",
            )

        # Identify the other participant.
        if user_role == UserRole.BUYER:
            seller = await repository.get_seller_by_id(
                db,
                conversation.seller_id,
            )

            recipient_id = seller.user_id

        else:
            recipient_id = conversation.buyer_id


        # Notify the other participant.
        await notification_service.create_notification(
            db=db,
            user_id=recipient_id,
            title="New Message",
            message=(
                f"You have received a new message "
                f"regarding order #{order_id}."
            ),
            notification_type="NEW_MESSAGE",
            reference_id=order_id,
        )

        await db.commit()
        await db.refresh(new_message)

        return new_message

    except Exception:
        await db.rollback()
        raise


async def get_messages(
    db: AsyncSession,
    order_id: int,
    user_id: int,
    user_role: UserRole,
    skip: int = 0,
    limit: int = 50,
):
    conversation = await get_or_create_conversation(
        db,
        order_id,
        user_id,
        user_role,
    )

    return await repository.get_conversation_messages(
        db,
        conversation.id,
        skip,
        limit,
    )


async def mark_as_read(
    db: AsyncSession,
    order_id: int,
    user_id: int,
    user_role: UserRole,
):
    try:
        conversation = await get_or_create_conversation(
            db,
            order_id,
            user_id,
            user_role,
        )

        updated_count = await repository.mark_messages_as_read(
            db,
            conversation.id,
            user_id,
        )

        await db.commit()

        return {
            "message": "Messages marked as read.",
            "updated_count": updated_count,
        }

    except Exception:
        await db.rollback()
        raise


async def get_my_conversations(
    db: AsyncSession,
    user_id: int,
):
    return await repository.get_user_conversations(
        db,
        user_id,
    )
