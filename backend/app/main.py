from __future__ import annotations

from fastapi import FastAPI

from app.api import api_router
from app.core import get_settings
from app.core.logging import configure_logging, get_logger
from app.core.request_id import add_request_id_middleware


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)
    log = get_logger().bind(service="cg-backend", env=settings.app_env)
    log.info("app_init")

    app = FastAPI(
        title="CG Backend",
        version="0.1.0",
    )
    app.middleware("http")(add_request_id_middleware)
    app.include_router(api_router)

    @app.get("/")
    def root() -> dict[str, str]:
        return {"name": "cg-backend", "status": "ok"}

    return app


app = create_app()
