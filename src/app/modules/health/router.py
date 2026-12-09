from fastapi import APIRouter, HTTPException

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