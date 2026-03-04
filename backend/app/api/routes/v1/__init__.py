from fastapi import APIRouter

from app.api.routes.v1 import chat, ingest
from app.api.routes.v1 import retrieve as retrieve_route

v1_router = APIRouter(prefix="/v1", tags=["v1"])
v1_router.include_router(chat.router, prefix="/chat", tags=["chat"])
v1_router.include_router(ingest.router, prefix="/ingest", tags=["ingest"])
v1_router.include_router(retrieve_route.router, prefix="/retrieve", tags=["retrieve"])
