
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.notifications.models import Notification


async def create_notification(
    db: AsyncSession,
    user_id: int,
    title: str,
    message: str,
    notification_type: str,
    reference_id: int | None = None,
):
    notification = Notification(
        user_id=user_id,
        title=title,
        message=message,
        notification_type=notification_type,
        reference_id=reference_id,
    )

    db.add(notification)
    await db.flush()

    return notification


async def get_user_notifications(
    db: AsyncSession,
    user_id: int,
    skip: int = 0,
    limit: int = 20,
):
    result = await db.execute(
        select(Notification)
        .where(Notification.user_id == user_id)
        .order_by(
            Notification.created_at.desc(),
            Notification.id.desc(),
        )
        .offset(skip)
        .limit(limit)
    )

    return result.scalars().all()


async def count_user_notifications(
    db: AsyncSession,
    user_id: int,
):
    result = await db.execute(
        select(func.count(Notification.id))
        .where(Notification.user_id == user_id)
    )

    return result.scalar_one()


async def count_unread_notifications(
    db: AsyncSession,
    user_id: int,
):
    result = await db.execute(
        select(func.count(Notification.id))
        .where(
            Notification.user_id == user_id,
            Notification.is_read.is_(False),
        )
    )

    return result.scalar_one()


async def mark_notification_as_read(
    db: AsyncSession,
    user_id: int,
    notification_id: int,
):
    result = await db.execute(
        update(Notification)
        .where(
            Notification.id == notification_id,
            Notification.user_id == user_id,
            Notification.is_read.is_(False),
        )
        .values(is_read=True)
    )

    await db.flush()

    return result.rowcount


async def mark_all_notifications_as_read(
    db: AsyncSession,
    user_id: int,
):
    result = await db.execute(
        update(Notification)
        .where(
            Notification.user_id == user_id,
            Notification.is_read.is_(False),
        )
        .values(is_read=True)
    )

    await db.flush()

    return result.rowcount
