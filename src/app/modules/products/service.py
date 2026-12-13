
import re
import unicodedata

from fastapi import HTTPException, status, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.utils import storage
from app.modules.products import repository
from app.modules.products.schemas import ProductCreate, ProductUpdate
from app.modules.categories import repository as category_repository
from app.modules.domains import repository as domain_repository
from app.modules.sellers import repository as seller_repository


def generate_slug(name: str) -> str:
    name = unicodedata.normalize("NFKD", name)
    name = name.encode("ascii", "ignore").decode("ascii")
    name = re.sub(r"[^a-zA-Z0-9]+", "-", name)
    return name.strip("-").lower()


async def validate_product_category(
    db: AsyncSession,
    seller_id: int,
    category_id: int,
):
    category = await category_repository.get_category_by_id(
        db, category_id
    )

    if not category or category.seller_id != seller_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Category not found",
        )

    if not category.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Category is inactive",
        )

    domain = await domain_repository.get_domain_by_id(
        db, category.domain_id
    )

    if not domain or not domain.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Category's domain is inactive",
        )

    return category


async def create_product(
    db: AsyncSession,
    user_id: int,
    payload: ProductCreate,
):
    seller = await seller_repository.get_seller_by_user_id(
        db, user_id
    )

    if not seller or not seller.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Active seller profile not found",
        )

    await validate_product_category(
        db, seller.id, payload.category_id
    )

    name = payload.name.strip()
    unit = payload.unit.strip()
    slug = generate_slug(name)

    if not slug:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid product name",
        )

    existing = await repository.get_product_by_slug(
        db, seller.id, slug
    )

    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Product already exists",
        )

    return await repository.create_product(
        db,
        seller_id=seller.id,
        category_id=payload.category_id,
        name=name,
        slug=slug,
        description=payload.description,
        price=payload.price,
        unit=unit,
        minimum_order_quantity=payload.minimum_order_quantity,
        available_stock=payload.available_stock,
    )


async def get_my_products(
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

    return await repository.get_seller_products(
        db, seller.id
    )


async def update_product(
    db: AsyncSession,
    user_id: int,
    product_id: int,
    payload: ProductUpdate,
):
    seller = await seller_repository.get_seller_by_user_id(
        db, user_id
    )

    if not seller:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Seller profile not found",
        )

    product = await repository.get_product_by_id(
        db, product_id
    )

    if not product or product.seller_id != seller.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product not found",
        )

    update_data = payload.model_dump(exclude_unset=True)

    # Extract stock adjustment separately.
    stock_adjustment = update_data.pop(
        "stock_adjustment", None
    )

    if "stock_adjustment" in payload.model_fields_set:
        if stock_adjustment is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Stock adjustment cannot be null.",
            )

        if product.available_stock is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    "Inventory tracking is disabled for this product."
                ),
            )

    # Validate category.
    if "category_id" in update_data:
        if update_data["category_id"] is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Category ID cannot be null",
            )

        await validate_product_category(
            db, seller.id, update_data["category_id"]
        )

    # Validate product name and generate slug.
    if "name" in update_data:
        if update_data["name"] is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Product name cannot be null",
            )

        name = update_data["name"].strip()
        slug = generate_slug(name)

        if not slug:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid product name",
            )

        existing = await repository.get_product_by_slug(
            db, seller.id, slug
        )

        if existing and existing.id != product.id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Product already exists",
            )

        update_data["name"] = name
        update_data["slug"] = slug

    # Validate product unit.
    if "unit" in update_data:
        if (
            not update_data["unit"]
            or not update_data["unit"].strip()
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Product unit cannot be empty",
            )

        update_data["unit"] = update_data["unit"].strip()

    updated_product = await repository.update_product(
        db,
        product,
        stock_adjustment=stock_adjustment,
        **update_data,
    )

    if updated_product is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Stock adjustment failed. "
                "The reduction cannot exceed the sellable stock, "
                "or the product inventory was changed concurrently."
            ),
        )

    return updated_product


async def delete_product(
    db: AsyncSession,
    user_id: int,
    product_id: int,
):
    seller = await seller_repository.get_seller_by_user_id(
        db, user_id
    )

    if not seller:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Seller profile not found",
        )

    product = await repository.get_product_by_id(
        db, product_id
    )

    if not product or product.seller_id != seller.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product not found",
        )

    await repository.delete_product(db, product)

    return {"message": "Product deleted successfully"}


async def upload_product_images(
    db: AsyncSession,
    user_id: int,
    product_id: int,
    files: list[UploadFile],
):
    seller = await seller_repository.get_seller_by_user_id(
        db, user_id
    )

    if not seller:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Seller profile not found",
        )

    product = await repository.get_product_by_id(
        db, product_id
    )

    if not product or product.seller_id != seller.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product not found",
        )

    if not files:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least one image is required",
        )

    existing_images = await repository.get_product_images(
        db, product.id
    )

    if len(existing_images) + len(files) > 5:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Maximum 5 images are allowed per product",
        )

    saved_images = []

    try:
        for index, file in enumerate(files):
            image_url = await storage.save_uploaded_image(
                file,
                seller.id,
                "products",
            )

            saved_images.append({
                "image_url": image_url,
                "display_order": len(existing_images) + index,
                "is_primary": (
                    not existing_images and index == 0
                ),
            })

        return await repository.create_product_images(
            db,
            product.id,
            saved_images,
        )

    except Exception:
        for image in saved_images:
            await storage.delete_stored_image(
                image["image_url"]
            )

        raise


async def get_product_images(
    db: AsyncSession,
    user_id: int,
    product_id: int,
):
    seller = await seller_repository.get_seller_by_user_id(
        db, user_id
    )

    if not seller:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Seller profile not found",
        )

    product = await repository.get_product_by_id(
        db, product_id
    )

    if not product or product.seller_id != seller.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product not found",
        )

    return await repository.get_product_images(
        db, product.id
    )


async def delete_product_image(
    db: AsyncSession,
    user_id: int,
    product_id: int,
    image_id: int,
):
    seller = await seller_repository.get_seller_by_user_id(
        db, user_id
    )

    if not seller:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Seller profile not found",
        )

    product = await repository.get_product_by_id(
        db, product_id
    )

    if not product or product.seller_id != seller.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product not found",
        )

    image = await repository.get_product_image_by_id(
        db, product.id, image_id
    )

    if not image:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product image not found",
        )

    image_url = image.image_url

    await repository.delete_product_image(db, image)

    await storage.delete_stored_image(image_url)

    return {"message": "Product image deleted successfully"}

async def set_primary_product_image(
    db: AsyncSession,
    user_id: int,
    product_id: int,
    image_id: int,
):
    seller = await seller_repository.get_seller_by_user_id(db, user_id)

    if not seller:
        raise HTTPException(status_code=404, detail="Seller profile not found")

    product = await repository.get_product_by_id(db, product_id)

    if not product or product.seller_id != seller.id:
        raise HTTPException(status_code=404, detail="Product not found")

    image = await repository.get_product_image_by_id(
        db, product.id, image_id
    )

    if not image:
        raise HTTPException(status_code=404, detail="Product image not found")

    return await repository.set_primary_product_image(
        db, product.id, image_id
    )