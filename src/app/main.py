from fastapi import FastAPI

from app.core.config import settings
from app.modules.health.router import router as health_router
from app.modules.users.router import router as user_router
from app.modules.auth.router import router as auth_router
from app.modules.domains.router import router as domain_router

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=settings.APP_DESCRIPTION,
    debug=settings.DEBUG
)

# Health module router initialization
app.include_router(health_router)

# Authentication module router initialization
app.include_router(auth_router)

# User module router initialization
app.include_router(user_router)

# Domain module router initialization
app.include_router(domain_router)