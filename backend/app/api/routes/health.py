from __future__ import annotations

from fastapi import APIRouter, Response, status
from psycopg import OperationalError
from psycopg import connect as pg_connect

from app import __version__
from app.core import get_settings

router = APIRouter()


@router.get("/healthz")
def healthz() -> dict[str, str]:
    settings = get_settings()
    return {"status": "ok", "env": settings.app_env, "version": __version__}


@router.get("/readyz")
def readyz(response: Response) -> dict[str, str]:
    settings = get_settings()
    try:
        with pg_connect(settings.database_url, connect_timeout=2) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
                cur.fetchone()
    except OperationalError:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"status": "not_ready", "dependency": "postgres"}

    return {"status": "ready"}
