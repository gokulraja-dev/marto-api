from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.connection import get_db
from app.modules.storefront import service
from app.modules.storefront.schemas import SellerStorefrontResponse

router = APIRouter(prefix="/storefront", tags=["Storefront"])


@router.get(
    "/{seller_slug}",
    response_model=SellerStorefrontResponse,
)
async def get_seller_storefront(
    seller_slug: str,
    db: AsyncSession = Depends(get_db),
):
    return await service.get_seller_storefront(db, seller_slug)