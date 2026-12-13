from fastapi import APIRouter, Depends, Response, Cookie
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Annotated

from app.database.connection import get_db
from app.core.config import settings
from app.core.dependencies import get_current_user
from app.core.rate_limit import login_rate_limit
from app.modules.users.models import User
from .schemas import LoginRequest, TokenResponse
from . import service

# Auth router initializatoin
router = APIRouter(
    prefix="/auth",
    tags=["Authentication"],
)

# Database Injection
db = Annotated[AsyncSession, Depends(get_db)]

@router.post(
    "/login",
    response_model=TokenResponse,
    dependencies=[Depends(login_rate_limit)],
)
async def login_router(
    payload: LoginRequest,
    response: Response,
    db: db,
):
    tokens = await service.login_user_service(db, payload)

    response.set_cookie(
        key="refresh_token",
        value=tokens["refresh_token"],
        httponly=True,
        secure=not settings.DEBUG,
        samesite="lax",
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        path="/auth",
    )

    return {
        "access_token": tokens["access_token"],
        "token_type": "bearer",
    }

@router.get("/me")
async def get_current_user_router(
    current_user: User = Depends(get_current_user),
):
    return {
        "id": current_user.id,
        "firstname": current_user.first_name,
        "lastname": current_user.last_name,
        "email": current_user.email,
        "role": current_user.role.value,
        "is_active": current_user.is_active,
    }


@router.post("/refresh", response_model=TokenResponse)
async def refresh_router(
    db: db,
    refresh_token: str | None = Cookie(default=None),
):
    return await service.refresh_access_token_service(
        db,
        refresh_token,
    )


@router.post("/logout")
async def logout_router(response: Response):
    response.delete_cookie(
        key="refresh_token",
        path="/auth",
        httponly=True,
        secure=not settings.DEBUG,
        samesite="lax",
    )

    return {
        "detail": "Logged out successfully",
    }