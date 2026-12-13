
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.notifications import repository


async def create_notification(
    db: AsyncSession,
    user_id: int,
    title: str,
    message: str,
    notification_type: str,
    reference_id: int | None = None,
):
    return await repository.create_notification(
        db=db,
        user_id=user_id,
        title=title,
        message=message,
        notification_type=notification_type,
        reference_id=reference_id,
    )


async def get_my_notifications(
    db: AsyncSession,
    user_id: int,
    skip: int = 0,
    limit: int = 20,
):
    notifications = await repository.get_user_notifications(
        db,
        user_id,
        skip,
        limit,
    )

    total = await repository.count_user_notifications(
        db,
        user_id,
    )

    unread_count = await repository.count_unread_notifications(
        db,
        user_id,
    )

    return {
        "notifications": notifications,
        "total": total,
        "unread_count": unread_count,
    }


async def mark_as_read(
    db: AsyncSession,
    user_id: int,
    notification_id: int,
):
    try:
        updated = await repository.mark_notification_as_read(
            db,
            user_id,
            notification_id,
        )

        if updated == 0:
            raise HTTPException(
                status_code=404,
                detail="Notification not found or already read.",
            )

        await db.commit()

        return {"message": "Notification marked as read."}

    except Exception:
        await db.rollback()
        raise


async def mark_all_as_read(
    db: AsyncSession,
    user_id: int,
):
    try:
        updated_count = await repository.mark_all_notifications_as_read(
            db,
            user_id,
        )

        await db.commit()

        return {
            "message": "All notifications marked as read.",
            "updated_count": updated_count,
        }

    except Exception:
        await db.rollback()
        raise
