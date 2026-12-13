from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from app.utils.storage import MEDIA_ROOT

from app.core.config import settings
from app.modules.health.router import router as health_router
from app.modules.users.router import router as user_router
from app.modules.auth.router import router as auth_router
from app.modules.domains.router import router as domain_router
from app.modules.sellers.router import router as seller_router
from app.modules.categories.router import router as categories_router
from app.modules.products.router import router as products_router
from app.modules.storefront.router import router as storefront_router
from app.modules.discovery.router import router as discovery_router
from app.modules.addresses.router import router as addresses_router
from app.modules.cart.router import router as cart_router
from app.modules.orders.router import router as orders_router
from app.modules.conversations.router import router as conversations_router
from app.modules.notifications.router import router as notifications_router

# App Initialization
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=settings.APP_DESCRIPTION,
    debug=settings.DEBUG
)

# Mounting the Image directory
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