import math
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.domains.models import Domain
from app.modules.sellers.models import Seller
from app.modules.categories.models import Category
from app.modules.discovery import repository
from app.modules.discovery.schemas import DiscoveryDomainResponse, DiscoveryCategoryResponse, DiscoveryProductResponse, DiscoveryProductDetailResponse, DiscoveryProductImageResponse, DiscoverySellerResponse, DiscoveryProductListResponse


async def list_domains(db: AsyncSession):
    domains = await repository.get_active_domains(db)

    return [
        DiscoveryDomainResponse(
            id=domain.id,
            name=domain.name,
            slug=domain.slug,
            description=domain.description,
            primary_image=next(
                (
                    image.image_url
                    for image in domain.images
                    if image.is_primary
                ),
                None,
            ),
        )
        for domain in domains
    ]

async def list_categories(db: AsyncSession):
    categories = await repository.get_active_categories(db)

    return [
        DiscoveryCategoryResponse(
            id=category.id,
            name=category.name,
            slug=category.slug,
            description=category.description,
            domain_id=category.domain_id,
            domain_name=domain_name,
            seller_id=category.seller_id,
            seller_name=seller_name,
        )
        for category, domain_name, seller_name in categories
    ]

async def list_products(
    db: AsyncSession,
    search: str | None = None,
    domain_id: int | None = None,
    category_id: int | None = None,
    seller_id: int | None = None,
    min_price: float | None = None,
    max_price: float | None = None,
    page: int = 1,
    limit: int = 20,
):
    filters = {
        "search": search,
        "domain_id": domain_id,
        "category_id": category_id,
        "seller_id": seller_id,
        "min_price": min_price,
        "max_price": max_price,
    }

    products = await repository.get_active_products(
        db=db,
        **filters,
        page=page,
        limit=limit,
    )

    total = await repository.count_active_products(
        db=db,
        **filters,
    )

    items = [
        # Keep your existing DiscoveryProductResponse mapping here.
        DiscoveryProductResponse(
            id=product.id,
            name=product.name,
            slug=product.slug,
            description=product.description,
            price=product.price,
            unit=product.unit,
            minimum_order_quantity=product.minimum_order_quantity,
            available_stock=product.available_stock,
            seller_id=product.seller_id,
            seller_name=seller_name,
            category_id=product.category_id,
            category_name=category_name,
            domain_id=domain_id_value,
            domain_name=domain_name,
            primary_image=next(
                (
                    image.image_url
                    for image in product.images
                    if image.is_primary
                ),
                None,
            ),
        )
        for (
            product,
            seller_name,
            category_name,
            domain_name,
            domain_id_value,
        ) in products
    ]

    return DiscoveryProductListResponse(
        items=items,
        total=total,
        page=page,
        limit=limit,
        total_pages=math.ceil(total / limit),
    )



async def get_product_details(db: AsyncSession, product_id: int):
    product = await repository.get_active_product_by_id(db, product_id)

    if not product:
        raise HTTPException(
            status_code=404,
            detail="Product not found",
        )

    seller = await db.get(Seller, product.seller_id)
    category = await db.get(Category, product.category_id)
    domain = await db.get(Domain, category.domain_id)

    return DiscoveryProductDetailResponse(
        id=product.id,
        name=product.name,
        slug=product.slug,
        description=product.description,
        price=product.price,
        unit=product.unit,
        minimum_order_quantity=product.minimum_order_quantity,
        available_stock=product.available_stock,
        seller_id=seller.id,
        seller_name=seller.business_name,
        category_id=category.id,
        category_name=category.name,
        domain_id=domain.id,
        domain_name=domain.name,
        primary_image=next(
            (
                image.image_url
                for image in product.images
                if image.is_primary
            ),
            None,
        ),
        images=[
            DiscoveryProductImageResponse.model_validate(image)
            for image in product.images
        ],
    )

async def list_sellers(db: AsyncSession):
    sellers = await repository.get_active_sellers(db)

    return [
        DiscoverySellerResponse(
            id=seller.id,
            business_name=seller.business_name,
            slug=seller.slug,
            description=seller.description,
            logo_url=seller.logo_url,
            city=seller.city,
            state=seller.state,
            country=seller.country,
            product_count=product_count,
        )
        for seller, product_count in sellers
    ]
