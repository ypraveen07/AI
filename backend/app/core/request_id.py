"""Request correlation ID: trace a request across logs and responses."""

from __future__ import annotations

import uuid
from collections.abc import Awaitable, Callable

from starlette.requests import Request
from starlette.responses import Response

REQUEST_ID_HEADER = "X-Request-ID"


async def add_request_id_middleware(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    """Read or generate request ID; set on state and response header."""
    raw = request.headers.get(REQUEST_ID_HEADER)
    request_id = raw.strip() if (raw and raw.strip()) else str(uuid.uuid4())
    request.state.request_id = request_id
    response = await call_next(request)
    response.headers[REQUEST_ID_HEADER] = request_id
    return response
