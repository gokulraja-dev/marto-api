from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .models import User, UserRole

# Method to get the user by email
async def get_user_by_email(db: AsyncSession, email: str) -> User | None:

    result = await db.execute(
        select(User).where(User.email == email)
    )

    return result.scalar_one_or_none()

# Method to get the user by user id
async def get_user_by_userid(db: AsyncSession, user_id: int) -> User | None:

    result = await db.execute(
        select(User).where(User.id == user_id)
    )

    return result.scalar_one_or_none()

# Method to create new user
async def create_user(db: AsyncSession, **kwargs) -> User:
    user = User(**kwargs)
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user

# Method to get the admin user
async def get_admin_user(db: AsyncSession) -> User:
    result = await db.execute(
        select(User).where(User.role == UserRole.ADMIN)
    )

    return result.scalar_one_or_none()