
import re
import unicodedata

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.categories import repository
from app.modules.categories.schemas import CategoryCreate, CategoryUpdate
from app.modules.domains import repository as domain_repository
from app.modules.sellers import repository as seller_repository


def generate_slug(name: str) -> str:
    name = unicodedata.normalize("NFKD", name)
    name = name.encode("ascii", "ignore").decode("ascii")
    name = re.sub(r"[^a-zA-Z0-9]+", "-", name)
    return name.strip("-").lower()


async def create_category(
    db: AsyncSession,
    user_id: int,
    payload: CategoryCreate,
):
    seller = await seller_repository.get_seller_by_user_id(
        db, user_id
    )

    if not seller:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Seller profile not found",
        )

    domain = await domain_repository.get_domain_by_id(
        db, payload.domain_id
    )

    if not domain or not domain.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Domain not found or inactive",
        )

    slug = generate_slug(payload.name)

    if not slug:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid category name",
        )

    existing = await repository.get_category_by_slug(
        db,
        seller.id,
        domain.id,
        slug,
    )

    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Category already exists",
        )

    return await repository.create_category(
        db,
        seller_id=seller.id,
        domain_id=domain.id,
        name=payload.name.strip(),
        slug=slug,
        description=payload.description,
    )


async def get_my_categories(
    db: AsyncSession,
    user_id: int,
):
    seller = await seller_repository.get_seller_by_user_id(
        db, user_id
    )

    if not seller:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Seller profile not found",
        )

    return await repository.get_seller_categories(
        db, seller.id
    )


async def update_category(
    db: AsyncSession,
    user_id: int,
    category_id: int,
    payload: CategoryUpdate,
):
    seller = await seller_repository.get_seller_by_user_id(
        db, user_id
    )

    if not seller:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Seller profile not found",
        )

    category = await repository.get_category_by_id(
        db, category_id
    )

    if not category or category.seller_id != seller.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Category not found",
        )

    update_data = payload.model_dump(exclude_unset=True)

    if "name" in update_data:
        name = update_data["name"].strip()

        if not name:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Category name cannot be empty",
            )

        slug = generate_slug(name)

        if not slug:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid category name",
            )

        existing = await repository.get_category_by_slug(
            db,
            seller.id,
            category.domain_id,
            slug,
        )

        if existing and existing.id != category.id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Category already exists",
            )

        update_data["name"] = name
        update_data["slug"] = slug

    return await repository.update_category(
        db, category, **update_data
    )


async def delete_category(
    db: AsyncSession,
    user_id: int,
    category_id: int,
):
    seller = await seller_repository.get_seller_by_user_id(
        db, user_id
    )

    if not seller:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Seller profile not found",
        )

    category = await repository.get_category_by_id(
        db, category_id
    )

    if not category or category.seller_id != seller.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Category not found",
        )

    try:
        await repository.delete_category(db, category)
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Category cannot be deleted while products "
                "reference it. Move or delete those products first."
            ),
        )

    return {"message": "Category deleted successfully"}
