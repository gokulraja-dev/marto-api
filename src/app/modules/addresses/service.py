
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.addresses import repository
from app.modules.addresses.schemas import AddressCreate, AddressUpdate


async def create_address(
    db: AsyncSession,
    buyer_id: int,
    address_data: AddressCreate,
):
    existing_addresses = await repository.get_buyer_addresses(
        db,
        buyer_id,
    )

    data = address_data.model_dump()

    data["buyer_id"] = buyer_id
    data["is_default"] = len(existing_addresses) == 0

    return await repository.create_address(db, data)


async def list_addresses(db: AsyncSession, buyer_id: int):
    return await repository.get_buyer_addresses(db, buyer_id)


async def get_address(
    db: AsyncSession,
    buyer_id: int,
    address_id: int,
):
    address = await repository.get_address_by_id(
        db,
        buyer_id,
        address_id,
    )

    if not address:
        raise HTTPException(
            status_code=404,
            detail="Address not found",
        )

    return address


async def update_address(
    db: AsyncSession,
    buyer_id: int,
    address_id: int,
    address_data: AddressUpdate,
):
    address = await get_address(db, buyer_id, address_id)

    update_data = address_data.model_dump(exclude_unset=True)

    # Required database fields cannot be set to null.
    required_fields = {
        "full_name",
        "phone",
        "address_line_1",
        "city",
        "state",
        "country",
        "postal_code",
        "address_type",
    }

    if any(
        field in update_data and update_data[field] is None
        for field in required_fields
    ):
        raise HTTPException(
            status_code=422,
            detail="Required address fields cannot be null",
        )

    return await repository.update_address(
        db,
        address,
        update_data,
    )


async def delete_address(
    db: AsyncSession,
    buyer_id: int,
    address_id: int,
):
    address = await get_address(db, buyer_id, address_id)

    await repository.delete_address(db, address)

    return {"message": "Address deleted successfully"}


async def set_default_address(
    db: AsyncSession,
    buyer_id: int,
    address_id: int,
):
    address = await get_address(db, buyer_id, address_id)

    return await repository.set_default_address(
        db,
        buyer_id,
        address.id,
    )
