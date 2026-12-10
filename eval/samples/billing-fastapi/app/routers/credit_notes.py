from fastapi import APIRouter, Depends, Request
from sqlalchemy import Connection, text

from app.auth import Session, current_session
from app.db import get_conn
from app.errors import invalid
from app.pagination import allow_query, is_uuid, page_envelope, parse_page, parse_sort
from app.schemas import credit_note_out, dump

router = APIRouter()

SORT_COLUMNS = {"issued_at": "issued_at", "created_at": "created_at"}


@router.get("/credit_notes")
def list_credit_notes(
    request: Request,
    session: Session = Depends(current_session),
    conn: Connection = Depends(get_conn),
):
    query = allow_query(request, {"page", "page_size", "sort", "invoice_id"})
    page = parse_page(query)
    order_by = parse_sort(query.get("sort"), SORT_COLUMNS, "-issued_at")

    where = ["tenant_id = :tenant_id", "deleted_at IS NULL"]
    params: dict = {"tenant_id": session.tenant_id}
    if "invoice_id" in query:
        if not is_uuid(query["invoice_id"]):
            raise invalid("invoice_id is not valid.", "invoice_id")
        where.append("invoice_id = :invoice_id")
        params["invoice_id"] = query["invoice_id"]

    condition = " AND ".join(where)
    total = conn.execute(text(f"SELECT count(*) FROM credit_notes WHERE {condition}"), params).scalar_one()
    rows = conn.execute(
        text(f"SELECT * FROM credit_notes WHERE {condition} ORDER BY {order_by}, id LIMIT :limit OFFSET :offset"),
        {**params, "limit": page.page_size, "offset": page.offset},
    ).mappings().all()
    return page_envelope([dump(credit_note_out(row)) for row in rows], total, page)
