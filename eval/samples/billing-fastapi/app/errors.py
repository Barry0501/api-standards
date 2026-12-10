import logging
import uuid

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError

logger = logging.getLogger("billing")


class JsonResponse(JSONResponse):
    media_type = "application/json; charset=utf-8"


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, details: list[dict] | None = None):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.details = details or []


class DependencyError(Exception):
    def __init__(self, service: str):
        super().__init__(f"{service} is unavailable")
        self.service = service


def invalid(message: str, field: str | None = None, issue: str = "INVALID_FORMAT") -> ApiError:
    details = [{"field": field, "issue": issue}] if field else []
    return ApiError(400, "INVALID_REQUEST", message, details)


def error_response(
    request: Request,
    status: int,
    code: str,
    message: str,
    details: list[dict] | None = None,
    headers: dict[str, str] | None = None,
) -> JsonResponse:
    body = {"error": {"code": code, "message": message, "details": details or [], "trace_id": str(uuid.uuid4())}}
    return JsonResponse(status_code=status, content=body, headers=headers)


ISSUES = {
    "missing": "REQUIRED",
    "string_too_short": "TOO_SHORT",
    "string_too_long": "TOO_LONG",
    "too_short": "TOO_SHORT",
    "too_long": "TOO_LONG",
    "greater_than": "MUST_BE_POSITIVE",
    "less_than_equal": "OUT_OF_RANGE",
    "literal_error": "NOT_ALLOWED_VALUE",
}


def _field(loc: tuple) -> str:
    path = ""
    for part in loc[1:]:
        path += f"[{part}]" if isinstance(part, int) else (f".{part}" if path else str(part))
    return path


async def api_error_handler(request: Request, exc: ApiError) -> JsonResponse:
    return error_response(request, exc.status, exc.code, exc.message, exc.details)


async def validation_error_handler(request: Request, exc: RequestValidationError) -> JsonResponse:
    details = [{"field": _field(e["loc"]), "issue": ISSUES.get(e["type"], "INVALID_FORMAT")} for e in exc.errors()]
    return error_response(request, 422, "VALIDATION_FAILED", "Some fields are invalid.", details)


async def dependency_error_handler(request: Request, exc: Exception) -> JsonResponse:
    logger.warning("dependency unavailable: %s", type(exc).__name__)
    return error_response(
        request,
        503,
        "SERVICE_UNAVAILABLE",
        "A dependency is temporarily unavailable. Try again later.",
        headers={"Retry-After": "5"},
    )


def register(app) -> None:
    app.add_exception_handler(ApiError, api_error_handler)
    app.add_exception_handler(RequestValidationError, validation_error_handler)
    app.add_exception_handler(DependencyError, dependency_error_handler)
    app.add_exception_handler(OperationalError, dependency_error_handler)
