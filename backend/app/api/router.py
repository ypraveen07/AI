from fastapi import APIRouter

from app.api.routes import health, ui
from app.api.routes.v1 import v1_router

api_router = APIRouter()
api_router.include_router(health.router, tags=["health"])
api_router.include_router(ui.router, tags=["ui"])
api_router.include_router(v1_router)
