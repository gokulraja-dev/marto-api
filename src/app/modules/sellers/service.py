
import re
import unicodedata

from fastapi import HTTPException, status
from fastapi import UploadFile
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.sellers import repository
from app.utils import storage
from app.modules.sellers.schemas import SellerCreate, SellerUpdate


def generate_slug(name: str) -> str:
    value = unicodedata.normalize("NFKD", name)
    value = value.encode("ascii", "ignore").decode("ascii")
    value = re.sub(r"[^a-zA-Z0-9]+", "-", value)

    return value.strip("-").lower()


async def generate_unique_slug(
    db: AsyncSession, business_name: str
) -> str:
    base_slug = generate_slug(business_name)

    if not base_slug:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Unable to generate a valid business slug",
        )

    slug = base_slug
    counter = 2

    while await repository.get_seller_by_slug(db, slug):
        slug = f"{base_slug}-{counter}"
        counter += 1

    return slug


async def create_seller(
    db: AsyncSession,
    user_id: int,
    payload: SellerCreate,
):
    existing_seller = await repository.get_seller_by_user_id(
        db, user_id
    )

    if existing_seller:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Seller profile already exists",
        )

    business_name = payload.business_name.strip()

    if not business_name:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Business name cannot be empty",
        )

    slug = await generate_unique_slug(db, business_name)

    try:
        return await repository.create_seller(
            db,
            user_id=user_id,
            business_name=business_name,
            slug=slug,
            description=payload.description,
            phone=payload.phone,
            email=str(payload.email) if payload.email else None,
            address=payload.address,
            city=payload.city,
            state=payload.state,
            country=payload.country,
            postal_code=payload.postal_code,
        )
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Seller profile already exists or slug conflict occurred",
        )


async def get_my_seller(
    db: AsyncSession, user_id: int
):
    seller = await repository.get_seller_by_user_id(db, user_id)

    if not seller:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Seller profile not found",
        )

    return seller


async def update_seller(
    db: AsyncSession,
    user_id: int,
    payload: SellerUpdate,
):
    seller = await get_my_seller(db, user_id)

    updates = payload.model_dump(exclude_unset=True)

    if not updates:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No fields provided for update",
        )

    if "business_name" in updates:
        if updates["business_name"] is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Business name cannot be null",
            )

        business_name = updates["business_name"].strip()

        if not business_name:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Business name cannot be empty",
            )

        updates["business_name"] = business_name

        new_slug = generate_slug(business_name)

        if not new_slug:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Unable to generate a valid business slug",
            )

        existing_seller = await repository.get_seller_by_slug(
            db, new_slug
        )

        if existing_seller and existing_seller.id != seller.id:
            updates["slug"] = await generate_unique_slug(
                db, business_name
            )
        else:
            updates["slug"] = new_slug

    try:
        return await repository.update_seller(
            db, seller, **updates
        )
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Business slug conflict occurred",
        )


async def upload_seller_logo(
    db: AsyncSession,
    user_id: int,
    file: UploadFile,
):
    seller = await get_my_seller(db, user_id)

    # Save the new logo first
    new_logo_url = await storage.save_uploaded_image(
        file,
        seller.id,
        "logo",
    )

    old_logo_url = seller.logo_url

    try:
        updated_seller = await repository.update_seller_logo(
            db,
            seller,
            new_logo_url,
        )
    except Exception:
        # Clean up the newly uploaded file if DB update fails
        await storage.delete_stored_image(new_logo_url)
        raise

    # Delete the previous logo only after DB update succeeds
    if old_logo_url:
        await storage.delete_stored_image(old_logo_url)

    return updated_seller


async def delete_seller_logo(
    db: AsyncSession,
    user_id: int,
):
    seller = await get_my_seller(db, user_id)

    if not seller.logo_url:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Seller logo not found",
        )

    old_logo_url = seller.logo_url

    updated_seller = await repository.update_seller_logo(
        db,
        seller,
        None,
    )

    await storage.delete_stored_image(old_logo_url)

    return updated_seller


async def upload_seller_images(
    db: AsyncSession,
    user_id: int,
    files: list[UploadFile],
):
    seller = await get_my_seller(db, user_id)

    if not files:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least one image is required",
        )

    existing_images = await repository.get_seller_images(
        db, seller.id
    )

    if len(existing_images) + len(files) > 10:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Maximum 10 gallery images are allowed",
        )

    saved_images = []

    try:
        for index, file in enumerate(files):
            image_url = await storage.save_uploaded_image(
                file,
                seller.id,
                "gallery",
            )

            saved_images.append({
                "image_url": image_url,
                "display_order": len(existing_images) + index,
            })

        return await repository.create_seller_images(
            db,
            seller.id,
            saved_images,
        )

    except Exception:
        for image in saved_images:
            await storage.delete_stored_image(image["image_url"])

        raise


async def get_my_seller_images(
    db: AsyncSession,
    user_id: int,
):
    seller = await get_my_seller(db, user_id)

    return await repository.get_seller_images(
        db,
        seller.id,
    )


async def delete_seller_image(
    db: AsyncSession,
    user_id: int,
    image_id: int,
):
    seller = await get_my_seller(db, user_id)

    image = await repository.get_seller_image_by_id(
        db,
        seller.id,
        image_id,
    )

    if not image:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Gallery image not found",
        )

    image_url = image.image_url

    await repository.delete_seller_image(db, image)

    await storage.delete_stored_image(image_url)

    return {"message": "Gallery image deleted successfully"}
