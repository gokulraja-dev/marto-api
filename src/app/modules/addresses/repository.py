
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.addresses.models import Address


async def create_address(db: AsyncSession, address_data: dict):
    address = Address(**address_data)

    db.add(address)
    await db.commit()
    await db.refresh(address)

    return address


async def get_address_by_id(
    db: AsyncSession,
    buyer_id: int,
    address_id: int,
):
    result = await db.execute(
        select(Address).where(
            Address.id == address_id,
            Address.buyer_id == buyer_id,
        )
    )

    return result.scalar_one_or_none()


async def get_buyer_addresses(db: AsyncSession, buyer_id: int):
    result = await db.execute(
        select(Address)
        .where(Address.buyer_id == buyer_id)
        .order_by(Address.is_default.desc(), Address.created_at.desc())
    )

    return result.scalars().all()


async def update_address(db: AsyncSession, address: Address, update_data: dict):
    for field, value in update_data.items():
        setattr(address, field, value)

    await db.commit()
    await db.refresh(address)

    return address


async def delete_address(db: AsyncSession, address: Address):
    await db.delete(address)
    await db.commit()


async def set_default_address(
    db: AsyncSession,
    buyer_id: int,
    address_id: int,
):
    await db.execute(
        update(Address)
        .where(Address.buyer_id == buyer_id)
        .values(is_default=False)
    )

    await db.execute(
        update(Address)
        .where(
            Address.id == address_id,
            Address.buyer_id == buyer_id,
        )
        .values(is_default=True)
    )

    await db.commit()

    return await get_address_by_id(db, buyer_id, address_id)
