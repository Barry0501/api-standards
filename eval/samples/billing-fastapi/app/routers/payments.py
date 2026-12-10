import base64
import binascii
import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import Connection, text

from app.auth import Session, current_session
from app.db import get_conn
from app.errors import ApiError, invalid
from app.pagination import allow_query, is_uuid, parse_page_size
from app.schemas import dump, payment_out

router = APIRouter()


def _encode_cursor(row) -> str:
    raw = f"{row['created_at'].isoformat()}|{row['id']}"
    return base64.urlsafe_b64encode(raw.encode()).decode()


def _decode_cursor(raw: str) -> tuple[datetime, uuid.UUID]:
    try:
        created_at, _, row_id = base64.urlsafe_b64decode(raw.encode()).decode().partition("|")
        return datetime.fromisoformat(created_at), uuid.UUID(row_id)
    except (ValueError, binascii.Error):
        raise invalid("cursor is not valid.", "cursor") from None


@router.get("/payments")
def list_payments(
    request: Request,
    session: Session = Depends(current_session),
    conn: Connection = Depends(get_conn),
):
    query = allow_query(request, {"cursor", "page_size", "invoice_id"})
    page_size = parse_page_size(query)

    where = ["tenant_id = :tenant_id", "deleted_at IS NULL"]
    params: dict = {"tenant_id": session.tenant_id, "limit": page_size + 1}
    if "invoice_id" in query:
        if not is_uuid(query["invoice_id"]):
            raise invalid("invoice_id is not valid.", "invoice_id")
        where.append("invoice_id = :invoice_id")
        params["invoice_id"] = query["invoice_id"]
    if "cursor" in query:
        params["cursor_at"], params["cursor_id"] = _decode_cursor(query["cursor"])
        where.append("(created_at, id) < (:cursor_at, :cursor_id)")

    rows = conn.execute(
        text(f"SELECT * FROM payments WHERE {' AND '.join(where)} ORDER BY created_at DESC, id DESC LIMIT :limit"),
        params,
    ).mappings().all()
    has_more = len(rows) > page_size
    rows = rows[:page_size]
    return {
        "data": [dump(payment_out(row)) for row in rows],
        "pagination": {
            "page_size": page_size,
            "next_cursor": _encode_cursor(rows[-1]) if has_more else None,
        },
    }


@router.get("/payments/{payment_id}")
def get_payment(
    payment_id: str,
    response: Response,
    session: Session = Depends(current_session),
    conn: Connection = Depends(get_conn),
):
    if not is_uuid(payment_id):
        raise ApiError(404, "PAYMENT_NOT_FOUND", "Payment not found.")
    row = conn.execute(
        text("SELECT * FROM payments WHERE id = :id AND deleted_at IS NULL"),
        {"id": payment_id},
    ).mappings().first()
    if row is None:
        raise ApiError(404, "PAYMENT_NOT_FOUND", "Payment not found.")
    if row["tenant_id"] != session.tenant_id:
        raise ApiError(403, "FORBIDDEN", "You may not view this payment.")
    response.headers["ETag"] = f'"{row["version"]}"'
    return {"data": dump(payment_out(row))}
