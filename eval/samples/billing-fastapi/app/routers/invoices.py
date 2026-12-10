import uuid

from fastapi import APIRouter, Depends, Header, Request, Response
from sqlalchemy import Connection, text

from app.audit import actor_from, record_audit
from app.auth import Session, current_session
from app.db import engine, get_conn, unit_of_work
from app.errors import ApiError, invalid
from app.pagination import allow_query, is_uuid, page_envelope, parse_if_match, parse_page
from app.schemas import InvoiceCreate, InvoicePatch, PaymentCreate, dump, invoice_out, payment_out

router = APIRouter()

SORT_COLUMNS = {"created_at": "created_at", "due_date": "due_date", "number": "number"}
FILTER_COLUMNS = {"status": "status", "customer_id": "customer_id"}
TRANSITIONS = {("DRAFT", "ISSUED"), ("ISSUED", "VOID")}


def _not_found() -> ApiError:
    return ApiError(404, "INVOICE_NOT_FOUND", "Invoice not found.")


def load_invoice(conn: Connection, tenant_id, invoice_id: str, for_update: bool = False):
    if not is_uuid(invoice_id):
        return None
    return conn.execute(
        text(
            "SELECT * FROM invoices WHERE id = :id AND tenant_id = :tenant_id AND deleted_at IS NULL"
            + (" FOR UPDATE" if for_update else "")
        ),
        {"id": invoice_id, "tenant_id": tenant_id},
    ).mappings().first()


def load_lines(conn: Connection, invoice_ids: list) -> dict:
    rows = conn.execute(
        text("SELECT * FROM invoice_lines WHERE invoice_id = ANY(:ids) AND deleted_at IS NULL ORDER BY position"),
        {"ids": invoice_ids},
    ).mappings().all()
    by_invoice: dict = {}
    for row in rows:
        by_invoice.setdefault(row["invoice_id"], []).append(row)
    return by_invoice


@router.get("/invoices/")
def list_invoices(
    request: Request,
    session: Session = Depends(current_session),
    conn: Connection = Depends(get_conn),
):
    query = allow_query(request, {"page", "page_size", "sort", "filter"})
    page = parse_page(query)

    clauses = []
    for part in query.get("sort", "-created_at").split(","):
        name = part.lstrip("-")
        clauses.append(f"{SORT_COLUMNS[name]} {'DESC' if part.startswith('-') else 'ASC'}")

    where = ["tenant_id = :tenant_id", "deleted_at IS NULL"]
    params: dict = {"tenant_id": session.tenant_id}
    if "filter" in query:
        for i, item in enumerate(query["filter"].split(";")):
            field, _, value = item.partition(":")
            if field not in FILTER_COLUMNS:
                raise invalid(f"Cannot filter by {field}.", "filter", "NOT_ALLOWED_VALUE")
            where.append(f"CAST({FILTER_COLUMNS[field]} AS text) = :f{i}")
            params[f"f{i}"] = value

    condition = " AND ".join(where)
    total = conn.execute(text(f"SELECT count(*) FROM invoices WHERE {condition}"), params).scalar_one()
    rows = conn.execute(
        text(f"SELECT * FROM invoices WHERE {condition} ORDER BY {', '.join(clauses)}, id LIMIT :limit OFFSET :offset"),
        {**params, "limit": page.page_size, "offset": page.offset},
    ).mappings().all()
    lines = load_lines(conn, [row["id"] for row in rows])
    return page_envelope([dump(invoice_out(row, lines.get(row["id"], []))) for row in rows], total, page)


@router.post("/invoices", status_code=201)
def create_invoice(
    body: InvoiceCreate,
    request: Request,
    response: Response,
    session: Session = Depends(current_session),
):
    invoice_id = str(uuid.uuid4())
    total = sum(line.quantity * line.unit_price.amount for line in body.lines)
    if total > 1_000_000_000_000_000:
        raise ApiError(422, "VALIDATION_FAILED", "Some fields are invalid.", [{"field": "lines", "issue": "OUT_OF_RANGE"}])
    with unit_of_work() as conn:
        customer = conn.execute(
            text("SELECT id FROM customers WHERE id = :id AND tenant_id = :tenant_id AND deleted_at IS NULL"),
            {"id": body.customer_id, "tenant_id": session.tenant_id},
        ).first()
        if customer is None:
            raise ApiError(
                422, "VALIDATION_FAILED", "Some fields are invalid.", [{"field": "customer_id", "issue": "NOT_ALLOWED_VALUE"}]
            )
        number = conn.execute(text("SELECT nextval('invoice_number_seq')")).scalar_one()
        invoice = conn.execute(
            text(
                """
                INSERT INTO invoices (id, tenant_id, customer_id, number, status, currency, total_amount, note,
                                      issued_at, due_date, paid_at, created_at, created_by, updated_at, updated_by, version)
                VALUES (:id, :tenant_id, :customer_id, :number, 'DRAFT', 'VND', :total, :note,
                        NULL, :due_date, NULL, now(), :user_id, now(), :user_id, 1)
                RETURNING *
                """
            ),
            {
                "id": invoice_id,
                "tenant_id": session.tenant_id,
                "customer_id": body.customer_id,
                "number": f"INV-{number:06d}",
                "total": total,
                "note": body.note,
                "due_date": body.due_date,
                "user_id": session.user_id,
            },
        ).mappings().one()
        lines = []
        for position, line in enumerate(body.lines):
            lines.append(
                conn.execute(
                    text(
                        """
                        INSERT INTO invoice_lines (id, tenant_id, invoice_id, position, description, quantity,
                                                   unit_price_amount, created_at, created_by, updated_at, updated_by, version)
                        VALUES (:id, :tenant_id, :invoice_id, :position, :description, :quantity,
                                :unit_price, now(), :user_id, now(), :user_id, 1)
                        RETURNING *
                        """
                    ),
                    {
                        "id": str(uuid.uuid4()),
                        "tenant_id": session.tenant_id,
                        "invoice_id": invoice_id,
                        "position": position,
                        "description": line.description,
                        "quantity": line.quantity,
                        "unit_price": line.unit_price.amount,
                        "user_id": session.user_id,
                    },
                ).mappings().one()
            )
        after = {**invoice, "lines": [dict(line) for line in lines]}
        record_audit(conn, actor_from(request, session), "INVOICE_CREATED", "invoice", invoice_id, None, after)

    response.headers["Location"] = f"/invoices/{invoice_id}"
    response.headers["ETag"] = f'"{invoice["version"]}"'
    return {"data": dump(invoice_out(invoice, lines))}


@router.get("/invoices/{invoice_id}")
def get_invoice(
    invoice_id: str,
    response: Response,
    session: Session = Depends(current_session),
    conn: Connection = Depends(get_conn),
):
    invoice = load_invoice(conn, session.tenant_id, invoice_id)
    if invoice is None:
        raise _not_found()
    lines = load_lines(conn, [invoice["id"]]).get(invoice["id"], [])
    response.headers["ETag"] = f'"{invoice["version"]}"'
    response.headers["Cache-Control"] = "public, max-age=3600"
    return {"data": dump(invoice_out(invoice, lines))}


@router.patch("/invoices/{invoice_id}")
def update_invoice(
    invoice_id: str,
    body: InvoicePatch,
    request: Request,
    response: Response,
    if_match: str | None = Header(default=None),
    session: Session = Depends(current_session),
):
    expected_version = parse_if_match(if_match)
    sent = body.model_fields_set
    if "due_date" in sent and body.due_date is None:
        raise ApiError(422, "VALIDATION_FAILED", "Some fields are invalid.", [{"field": "due_date", "issue": "REQUIRED"}])
    if "status" in sent and body.status is None:
        raise ApiError(422, "VALIDATION_FAILED", "Some fields are invalid.", [{"field": "status", "issue": "REQUIRED"}])

    with unit_of_work() as conn:
        current = load_invoice(conn, session.tenant_id, invoice_id, for_update=True)
        if current is None:
            raise _not_found()
        if current["version"] != expected_version:
            raise ApiError(412, "VERSION_CONFLICT", "The invoice was changed by someone else. Reload it and try again.")
        if "status" in sent and (current["status"], body.status) not in TRANSITIONS:
            raise ApiError(
                422, "VALIDATION_FAILED", "Some fields are invalid.", [{"field": "status", "issue": "INVALID_STATE_TRANSITION"}]
            )

        status = body.status if "status" in sent else current["status"]
        invoice = conn.execute(
            text(
                """
                UPDATE invoices
                   SET due_date = :due_date, note = :note, status = :status,
                       issued_at = CASE WHEN :issuing THEN now() ELSE issued_at END,
                       updated_at = now(), updated_by = :user_id, version = version + 1
                 WHERE id = :id
                 RETURNING *
                """
            ),
            {
                "id": current["id"],
                "due_date": body.due_date if "due_date" in sent else current["due_date"],
                "note": body.note if "note" in sent else current["note"],
                "status": status,
                "issuing": current["status"] == "DRAFT" and status == "ISSUED",
                "user_id": session.user_id,
            },
        ).mappings().one()
        record_audit(conn, actor_from(request, session), "INVOICE_UPDATED", "invoice", current["id"], current, invoice)
        lines = load_lines(conn, [invoice["id"]]).get(invoice["id"], [])

    response.headers["ETag"] = f'"{invoice["version"]}"'
    return {"data": dump(invoice_out(invoice, lines))}


@router.post("/invoices/{invoice_id}/payments", status_code=201)
def record_payment(
    invoice_id: str,
    body: PaymentCreate,
    request: Request,
    response: Response,
    session: Session = Depends(current_session),
):
    actor = actor_from(request, session)
    payment_id = str(uuid.uuid4())
    with engine.connect() as conn:
        invoice = load_invoice(conn, session.tenant_id, invoice_id, for_update=True)
        if invoice is None:
            raise _not_found()
        if invoice["status"] != "ISSUED":
            raise ApiError(409, "INVOICE_NOT_PAYABLE", "Only an issued invoice accepts payments.")
        payment = conn.execute(
            text(
                """
                INSERT INTO payments (id, tenant_id, invoice_id, amount, currency, method, reference, paid_time,
                                      created_at, created_by, updated_at, updated_by, version)
                VALUES (:id, :tenant_id, :invoice_id, :amount, :currency, :method, :reference, now(),
                        now(), :user_id, now(), :user_id, 1)
                RETURNING *
                """
            ),
            {
                "id": payment_id,
                "tenant_id": session.tenant_id,
                "invoice_id": invoice["id"],
                "amount": body.amount.amount,
                "currency": body.amount.currency,
                "method": body.method,
                "reference": body.reference,
                "user_id": session.user_id,
            },
        ).mappings().one()
        record_audit(conn, actor, "PAYMENT_RECORDED", "payment", payment_id, None, payment)
        conn.commit()

        paid = conn.execute(
            text("SELECT COALESCE(sum(amount), 0) FROM payments WHERE invoice_id = :id AND deleted_at IS NULL"),
            {"id": invoice["id"]},
        ).scalar_one()
        if paid >= invoice["total_amount"]:
            updated = conn.execute(
                text(
                    """
                    UPDATE invoices
                       SET status = 'PAID', paid_at = now(), updated_at = now(), updated_by = :user_id,
                           version = version + 1
                     WHERE id = :id
                     RETURNING *
                    """
                ),
                {"id": invoice["id"], "user_id": session.user_id},
            ).mappings().one()
            record_audit(conn, actor, "INVOICE_PAID", "invoice", invoice["id"], invoice, updated)
        conn.commit()

    response.headers["Location"] = f"/payments/{payment_id}"
    response.headers["ETag"] = f'"{payment["version"]}"'
    return {"data": dump(payment_out(payment))}
