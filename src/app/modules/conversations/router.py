
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.connection import get_db
from app.core.dependencies import get_current_user
from app.modules.users.models import User, UserRole
from app.modules.conversations import service
from app.modules.conversations.schemas import (
    MessageCreate,
    MessageResponse,
    ConversationResponse,
)

router = APIRouter(
    prefix="/conversations",
    tags=["Conversations"],
)


@router.post(
    "/{order_id}/messages",
    response_model=MessageResponse,
)
async def send_message(
    order_id: int,
    message_data: MessageCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await service.send_message(
        db=db,
        order_id=order_id,
        user_id=current_user.id,
        user_role=current_user.role,
        message_data=message_data,
    )


@router.get(
    "/{order_id}/messages",
    response_model=list[MessageResponse],
)
async def get_messages(
    order_id: int,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await service.get_messages(
        db=db,
        order_id=order_id,
        user_id=current_user.id,
        user_role=current_user.role,
        skip=skip,
        limit=limit,
    )


@router.patch(
    "/{order_id}/read",
)
async def mark_as_read(
    order_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await service.mark_as_read(
        db=db,
        order_id=order_id,
        user_id=current_user.id,
        user_role=current_user.role,
    )


@router.get(
    "",
    response_model=list[ConversationResponse],
)
async def get_my_conversations(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await service.get_my_conversations(
        db=db,
        user_id=current_user.id,
    )
