from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from typing import Annotated

from app.core.rate_limit import register_rate_limit
from app.database.connection import get_db
from . schemas import UserCreate
from . import service

# User router initialization
router = APIRouter(
    prefix="/user",
    tags=["Users"]
)

# Database Injection
db = Annotated[AsyncSession, Depends(get_db)]

# Router to create new user
@router.post(
        "",
        status_code=status.HTTP_201_CREATED,
        dependencies=[Depends(register_rate_limit)],
        summary="Create new user",
        description="Register new user to the platform"
    )
async def create_user_router(db: db, payload: UserCreate):
    return await service.create_user_service(db, payload)