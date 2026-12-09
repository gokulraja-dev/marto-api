from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from .service import check_database
from app.database.connection import get_db

# Router Initialization
router = APIRouter(
    prefix="/health",
    tags=["Health"]
)

# Marto-API health checking endpoint
@router.get("", description="Marto API health checking endpoint", summary="Marto API health")
async def api_health():
    return {
        "status": "Healthy",
        "message": "Marto API is running"
    }

@router.get("/db")
async def database_health(db: AsyncSession = Depends(get_db)):
    if not await check_database(db):
        raise HTTPException(
            status_code=503,
            detail={
                "status": "unhealthy",
                "message": "Database connection failed",
            },
        )

    return {
        "status": "healthy",
        "message": "Database connection successful",
    }