import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exception_handlers import http_exception_handler
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.config import settings
from app.core.logging import get_logger, setup_logging
from app.database.connection import engine
from app.modules.addresses.router import router as addresses_router
from app.modules.auth.router import router as auth_router
from app.modules.cart.router import router as cart_router
from app.modules.categories.router import router as categories_router
from app.modules.conversations.router import router as conversations_router
from app.modules.discovery.router import router as discovery_router
from app.modules.domains.router import router as domain_router
from app.modules.health.router import router as health_router
from app.modules.notifications.router import router as notifications_router
from app.modules.orders.router import router as orders_router
from app.modules.products.router import router as products_router
from app.modules.sellers.router import router as seller_router
from app.modules.storefront.router import router as storefront_router
from app.modules.users.router import router as user_router
from app.utils.storage import MEDIA_ROOT

setup_logging()
logger = get_logger("app")


def check_runtime_environment() -> None:
    """Fail fast in production if storage is unusable. Never prints secrets or the DB URL."""
    if settings.DEBUG:
        return
    if not os.access(MEDIA_ROOT, os.W_OK):
        raise RuntimeError("MEDIA_ROOT is not writable")
    prefix = "sqlite+aiosqlite:///"
    if settings.DATABASE_URL.startswith(prefix):
        db_path = Path(settings.DATABASE_URL.removeprefix(prefix))
        if not db_path.parent.is_dir():
            raise RuntimeError("The directory for the SQLite database does not exist")


@asynccontextmanager
async def lifespan(_: FastAPI):
    try:
        check_runtime_environment()
    except RuntimeError as exc:
        logger.critical("app.startup_failed", extra={"reason": str(exc)})
        raise
    logger.info(
        "app.startup",
        extra={
            "version": settings.APP_VERSION,
            "debug": settings.DEBUG,
            "rate_limit_enabled": settings.RATE_LIMIT_ENABLED,
        },
    )
    yield
    await engine.dispose()
    logger.info("app.shutdown")


# App Initialization
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=settings.APP_DESCRIPTION,
    debug=settings.DEBUG,
    lifespan=lifespan,
)


@app.exception_handler(StarletteHTTPException)
async def log_http_exceptions(request: Request, exc: StarletteHTTPException):
    # Auth failures and server errors only; no headers, cookies or bodies are logged.
    if exc.status_code in (401, 403, 429) or exc.status_code >= 500:
        logger.warning(
            "api.error",
            extra={
                "method": request.method,
                "path": request.url.path,
                "status": exc.status_code,
                "client_ip": request.client.host if request.client else None,
            },
        )
    return await http_exception_handler(request, exc)


@app.middleware("http")
async def unhandled_error_guard(request: Request, call_next):
    try:
        return await call_next(request)
    # Intentionally broad: this is the last-resort guard that turns any unexpected failure into a
    # generic 500 and keeps exception text (which can embed user input) out of logs and responses.
    except Exception as exc:  # noqa: BLE001
        # Log the exception type only: messages can embed SQL parameters or user input.
        event = "db.error" if isinstance(exc, SQLAlchemyError) else "api.unhandled_exception"
        logger.error(
            event,
            extra={
                "method": request.method,
                "path": request.url.path,
                "error_type": type(exc).__name__,
            },
        )
        return JSONResponse(status_code=500, content={"detail": "Internal server error"})


# Mounting the Image directory
MEDIA_ROOT.mkdir(parents=True, exist_ok=True)
app.mount(
    "/media",
    StaticFiles(directory=MEDIA_ROOT),
    name="media",
)

# Health module router initialization
app.include_router(health_router)

# Authentication module router initialization
app.include_router(auth_router)

# User module router initialization
app.include_router(user_router)

# Domain module router initialization
app.include_router(domain_router)

# Seller module router initialization
app.include_router(seller_router)

# Categories module router initialization
app.include_router(categories_router)

# Products module router initialization
app.include_router(products_router)

# Storefront module router initialization
app.include_router(storefront_router)

# Domain discovery router initialization
app.include_router(discovery_router)

# Addresses module router initialization
app.include_router(addresses_router)

# Cart module router initialization
app.include_router(cart_router)

# Orders module router initialization
app.include_router(orders_router)

# Converstation module router initializatio
app.include_router(conversations_router)

# Notifications module router initialization
app.include_router(notifications_router)