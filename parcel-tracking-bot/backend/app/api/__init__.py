from fastapi import APIRouter

from . import analytics, notifications, packages, support, users

api_router = APIRouter(prefix="/api")
for r in (users.router, packages.router, analytics.router, notifications.router, support.router):
    api_router.include_router(r)
