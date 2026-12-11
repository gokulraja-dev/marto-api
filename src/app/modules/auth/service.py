import jwt

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, create_refresh_token, verify_password, decode_access_token

from app.modules.users.repository import get_user_by_email, get_user_by_userid
from . schemas import LoginRequest

# Login Service
async def login_user_service(db: AsyncSession, payload: LoginRequest):

    # Find user email
    user = await get_user_by_email(db, payload.email)

    # Verify credentials
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={
                "WWW-Authenticate": "Bearer"
            }
        )

    # Checkout user status
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account is inactive"
        )

    # Generate access token
    token_data = {
        "sub": str(user.id),
        "role": user.role
    }

    access_token = create_access_token(token_data)

    # Generate refresh token
    refresh_token_data = {
        "sub": str(user.id)
    }

    refresh_token = create_refresh_token(refresh_token_data)

    return {
        "access_token": access_token,
        "refresh_token": refresh_token
    }

# Mehtod to re-generate access token using valid refresh token
async def refresh_access_token_service(db: AsyncSession, refresh_token: str) -> dict:

    if not refresh_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token missing"
        )

    try:
        payload = decode_access_token(refresh_token)

        if payload.get("type") != "refresh":
            raise ValueError("Invalid token type")

        user_id = int(payload["sub"])

    except (jwt.InvalidTokenError, ValueError, KeyError, TypeError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token",
        )

    user = await get_user_by_userid(db, user_id)

    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token",
        )

    access_token = create_access_token({
        "sub": str(user.id),
        "role": user.role.value,
    })

    return {
        "access_token": access_token,
        "token_type": "bearer",
    }