import re
from dataclasses import dataclass
from datetime import datetime

from fastapi import Request

from app.errors import ApiError, invalid

UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.I)
POSITIVE_RE = re.compile(r"^[1-9][0-9]{0,8}$")
TIMESTAMP_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{1,6})?Z$")
MAX_PAGE_SIZE = 50


@dataclass(frozen=True)
class Page:
    page: int
    page_size: int

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


def is_uuid(value: str | None) -> bool:
    return value is not None and bool(UUID_RE.match(value))


def allow_query(request: Request, allowed: set[str]) -> dict[str, str]:
    values: dict[str, str] = {}
    for key in request.query_params.keys():
        if key not in allowed:
            raise invalid(f"Unknown query parameter: {key}.", key, "NOT_ALLOWED_VALUE")
        given = request.query_params.getlist(key)
        if len(given) > 1:
            raise invalid(f"{key} must be given once.", key)
        values[key] = given[0]
    return values


def _positive_int(raw: str, field: str) -> int:
    if not POSITIVE_RE.match(raw):
        raise invalid(f"{field} must be a positive integer.", field)
    return int(raw)


def parse_page_size(query: dict[str, str]) -> int:
    page_size = _positive_int(query["page_size"], "page_size") if "page_size" in query else 10
    if page_size > MAX_PAGE_SIZE:
        raise invalid(f"page_size must be at most {MAX_PAGE_SIZE}.", "page_size", "OUT_OF_RANGE")
    return page_size


def parse_page(query: dict[str, str]) -> Page:
    page = _positive_int(query["page"], "page") if "page" in query else 1
    return Page(page=page, page_size=parse_page_size(query))


def parse_sort(raw: str | None, columns: dict[str, str], default: str) -> str:
    clauses = []
    for part in (raw or default).split(","):
        descending = part.startswith("-")
        name = part[1:] if descending else part
        if name not in columns:
            raise invalid(f'Cannot sort by "{part}".', "sort", "NOT_ALLOWED_VALUE")
        clauses.append(f"{columns[name]} {'DESC' if descending else 'ASC'}")
    return ", ".join(clauses)


def parse_timestamp(raw: str, field: str) -> datetime:
    try:
        if not TIMESTAMP_RE.match(raw):
            raise ValueError(raw)
        return datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        raise invalid(f"{field} must be an RFC 3339 UTC timestamp.", field) from None


def parse_if_match(raw: str | None) -> int | None:
    if raw is None:
        raise ApiError(400, "IF_MATCH_REQUIRED", "Send If-Match with the ETag you last read.")
    match = re.fullmatch(r'"([1-9][0-9]{0,8})"', raw)
    return int(match.group(1)) if match else None


def page_envelope(items: list, total_items: int, page: Page) -> dict:
    return {
        "data": items,
        "pagination": {
            "page": page.page,
            "page_size": page.page_size,
            "total_items": total_items,
            "total_pages": -(-total_items // page.page_size),
        },
    }
