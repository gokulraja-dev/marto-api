from fastapi import FastAPI

from app.core.config import settings
from app.modules.health.router import router as health_router

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=settings.APP_DESCRIPTION,
    debug=settings.DEBUG
)

# Health module router initialization
app.include_router(health_router)