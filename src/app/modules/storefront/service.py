from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.storefront import repository
from app.modules.storefront.schemas import SellerStorefrontResponse

async def get_seller_storefront(
    db: AsyncSession,
    seller_slug: str,
):
    seller = await repository.get_public_seller_by_slug(
        db, seller_slug
    )

    if not seller:
        raise HTTPException(
            status_code=404,
            detail="Seller storefront not found",
        )

    categories = await repository.get_public_seller_categories(
        db, seller.id
    )

    products = await repository.get_public_seller_products(
        db, seller.id
    )

    return SellerStorefrontResponse(
        business_name=seller.business_name,
        slug=seller.slug,
        description=seller.description,
        logo_url=seller.logo_url,
        city=seller.city,
        state=seller.state,
        country=seller.country,
        images=seller.images,
        categories=categories,
        products=products,
    )