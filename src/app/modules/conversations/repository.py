
from sqlalchemy import or_, select, update, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.conversations.models import Conversation, Message
from app.modules.sellers.models import Seller


async def create_conversation(
    db: AsyncSession,
    order_id: int,
    buyer_id: int,
    seller_id: int,
):
    conversation = Conversation(
        order_id=order_id,
        buyer_id=buyer_id,
        seller_id=seller_id,
    )

    db.add(conversation)
    await db.flush()

    return conversation


async def get_conversation_by_order(
    db: AsyncSession,
    order_id: int,
):
    result = await db.execute(
        select(Conversation).where(
            Conversation.order_id == order_id
        )
    )

    return result.scalar_one_or_none()


async def create_message(
    db: AsyncSession,
    conversation_id: int,
    sender_id: int,
    message: str,
):
    new_message = Message(
        conversation_id=conversation_id,
        sender_id=sender_id,
        message=message,
    )

    db.add(new_message)

    await db.execute(
        update(Conversation)
        .where(Conversation.id == conversation_id)
        .values(updated_at=func.now())
    )

    await db.flush()

    return new_message


async def get_conversation_messages(
    db: AsyncSession,
    conversation_id: int,
    skip: int = 0,
    limit: int = 50,
):
    result = await db.execute(
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.created_at.asc(), Message.id.asc())
        .offset(skip)
        .limit(limit)
    )

    return result.scalars().all()


async def mark_messages_as_read(
    db: AsyncSession,
    conversation_id: int,
    user_id: int,
):
    result = await db.execute(
        update(Message)
        .where(
            Message.conversation_id == conversation_id,
            Message.sender_id != user_id,
            Message.is_read.is_(False),
        )
        .values(is_read=True)
    )

    await db.flush()

    return result.rowcount


async def get_user_conversations(
    db: AsyncSession,
    user_id: int,
):
    result = await db.execute(
        select(Conversation)
        .join(
            Seller,
            Conversation.seller_id == Seller.id,
        )
        .where(
            or_(
                Conversation.buyer_id == user_id,
                Seller.user_id == user_id,
            )
        )
        .order_by(
            Conversation.updated_at.desc(),
            Conversation.id.desc(),
        )
    )

    return result.scalars().all()

async def get_seller_by_id(
    db: AsyncSession,
    seller_id: int,
):
    result = await db.execute(
        select(Seller).where(Seller.id == seller_id)
    )

    return result.scalar_one_or_none()