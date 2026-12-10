from fastapi import HTTPException, status
from fastapi.responses import JSONResponse

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from .schemas import UserCreate
from .models import UserRole
from . import repository

# Service to register a new user
async def create_user_service(db:AsyncSession, payload: UserCreate):

    # Prevent public admin registration
    if payload.role == UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin registration is not allowed",
        )

    # Check whether email already exists
    existing_user = await repository.get_user_by_email(
        db,
        payload.email,
    )

    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email is already registered",
        )

    # Password hashing
    password_hash = hash_password(payload.password)

    # Create user record
    user_data = {
        "first_name": payload.firstname,
        "last_name": payload.lastname,
        "email": str(payload.email),
        "password_hash": password_hash,
        "role": payload.role,
    }

    await repository.create_user(db, **user_data)

    return {
        "detail": "User created successfully",
    }