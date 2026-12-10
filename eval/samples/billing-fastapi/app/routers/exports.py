import uuid

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import text

from app import http_client
from app.audit import actor_from, record_audit
from app.auth import Session, current_session
from app.db import engine, unit_of_work
from app.schemas import StatementExportCreate, StatementExportOut, dump

router = APIRouter()


@router.post("/statement-exports", status_code=201)
def create_statement_export(
    body: StatementExportCreate,
    request: Request,
    response: Response,
    session: Session = Depends(current_session),
):
    with engine.connect() as conn:
        invoices = conn.execute(
            text(
                """
                SELECT i.id, i.number, i.total_amount, i.currency, i.due_date, c.name AS customer_name
                  FROM invoices i JOIN customers c ON c.id = i.customer_id
                 WHERE i.tenant_id = :tenant_id AND i.deleted_at IS NULL AND to_char(i.due_date, 'YYYY-MM') = :period
                 ORDER BY i.number
                """
            ),
            {"tenant_id": session.tenant_id, "period": body.period},
        ).mappings().all()

    pages = []
    for invoice in invoices:
        rendered = http_client.render(
            "/render/invoice",
            {
                "number": invoice["number"],
                "customer": invoice["customer_name"],
                "total": {"amount": invoice["total_amount"], "currency": invoice["currency"]},
                "due_date": invoice["due_date"].isoformat(),
            },
        )
        pages.append(rendered["page_id"])
    bundle = http_client.render("/bundle", {"pages": pages})

    export_id = str(uuid.uuid4())
    with unit_of_work() as conn:
        row = conn.execute(
            text(
                """
                INSERT INTO statement_exports (id, tenant_id, period, invoice_count, file_url,
                                               created_at, created_by, updated_at, updated_by, version)
                VALUES (:id, :tenant_id, :period, :count, :file_url, now(), :user_id, now(), :user_id, 1)
                RETURNING *
                """
            ),
            {
                "id": export_id,
                "tenant_id": session.tenant_id,
                "period": body.period,
                "count": len(invoices),
                "file_url": bundle["url"],
                "user_id": session.user_id,
            },
        ).mappings().one()
        record_audit(conn, actor_from(request, session), "STATEMENT_EXPORT_CREATED", "statement_export", export_id, None, row)

    response.headers["Location"] = f"/statement-exports/{export_id}"
    out = StatementExportOut(
        id=export_id,
        period=row["period"],
        invoice_count=row["invoice_count"],
        file_url=row["file_url"],
        created_at=row["created_at"],
    )
    return {"data": dump(out)}
