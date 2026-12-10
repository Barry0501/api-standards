import logging
import uuid

from fastapi import Request

from app.config import settings
from app.errors import error_response

logger = logging.getLogger("billing")

BODY_METHODS = {"POST", "PUT", "PATCH"}
WRITE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def _has_body(request: Request) -> bool:
    return request.headers.get("content-length", "0") != "0" or "transfer-encoding" in request.headers


async def require_json(request: Request, call_next):
    if request.method in BODY_METHODS and _has_body(request):
        content_type = request.headers.get("content-type", "").split(";")[0].strip().lower()
        if content_type != "application/json":
            return error_response(request, 400, "INVALID_REQUEST", "Content-Type must be application/json.")
    return await call_next(request)


async def check_origin(request: Request, call_next):
    if request.method in WRITE_METHODS:
        origin = request.headers.get("origin")
        if origin is None or origin not in settings.allowed_origins:
            return error_response(request, 403, "FORBIDDEN", "This origin may not send write requests.")
    return await call_next(request)


async def request_context(request: Request, call_next):
    request_id = str(uuid.uuid4())
    request.state.request_id = request_id
    try:
        response = await call_next(request)
    except Exception:
        logger.exception("unhandled error", extra={"trace_id": request_id})
        response = error_response(request, 500, "INTERNAL_ERROR", "An unexpected error occurred.")
    response.headers["X-Request-Id"] = request_id
    response.headers.setdefault("Cache-Control", "no-store")
    return response


def register(app) -> None:
    # The last one registered runs first.
    app.middleware("http")(require_json)
    app.middleware("http")(check_origin)
    app.middleware("http")(request_context)
