from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.connection import get_db
from app.modules.discovery import service
from app.modules.discovery.schemas import DiscoveryDomainResponse, DiscoveryCategoryResponse, DiscoveryProductDetailResponse, DiscoverySellerResponse, DiscoveryProductListResponse

router = APIRouter(prefix="/discovery", tags=["Discovery"])


@router.get("/domains", response_model=list[DiscoveryDomainResponse])
async def list_domains(db: AsyncSession = Depends(get_db)):
    return await service.list_domains(db)


@router.get("/categories", response_model=list[DiscoveryCategoryResponse])
async def list_categories(db: AsyncSession = Depends(get_db)):
    return await service.list_categories(db)


@router.get("/products", response_model=DiscoveryProductListResponse)
async def list_products(
    search: str | None = None,
    domain_id: int | None = None,
    category_id: int | None = None,
    seller_id: int | None = None,
    min_price: float | None = Query(default=None, ge=0),
    max_price: float | None = Query(default=None, ge=0),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    return await service.list_products(
        db=db,
        search=search,
        domain_id=domain_id,
        category_id=category_id,
        seller_id=seller_id,
        min_price=min_price,
        max_price=max_price,
        page=page,
        limit=limit,
    )

@router.get(
    "/products/{product_id}",
    response_model=DiscoveryProductDetailResponse,
)
async def get_product_details(
    product_id: int,
    db: AsyncSession = Depends(get_db),
):
    return await service.get_product_details(db, product_id)

@router.get("/sellers", response_model=list[DiscoverySellerResponse])
async def list_sellers(db: AsyncSession = Depends(get_db)):
    return await service.list_sellers(db)