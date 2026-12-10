import json
import uuid

from fastapi import APIRouter, Depends, Header, Request, Response
from sqlalchemy import Connection, text
from sqlalchemy.exc import IntegrityError

from app.audit import actor_from, record_audit
from app.auth import Session, current_session
from app.db import get_conn, unit_of_work
from app.errors import ApiError
from app.pagination import allow_query, is_uuid, page_envelope, parse_if_match, parse_page, parse_sort, parse_timestamp
from app.schemas import CustomerCreate, CustomerReplace, customer_out, dump

router = APIRouter()

SORT_COLUMNS = {"created_at": "created_at", "name": "name"}


def _not_found() -> ApiError:
    return ApiError(404, "CUSTOMER_NOT_FOUND", "Customer not found.")


def _email_taken() -> ApiError:
    return ApiError(409, "CUSTOMER_EMAIL_TAKEN", "Another customer already uses this email.")


def _version_conflict() -> ApiError:
    return ApiError(412, "VERSION_CONFLICT", "The customer was changed by someone else. Reload it and try again.")


def load_customer(conn: Connection, tenant_id, customer_id: str, for_update: bool = False):
    if not is_uuid(customer_id):
        return None
    return conn.execute(
        text(
            "SELECT * FROM customers WHERE id = :id AND tenant_id = :tenant_id AND deleted_at IS NULL"
            + (" FOR UPDATE" if for_update else "")
        ),
        {"id": customer_id, "tenant_id": tenant_id},
    ).mappings().first()


@router.get("/customers")
def list_customers(
    request: Request,
    session: Session = Depends(current_session),
    conn: Connection = Depends(get_conn),
):
    query = allow_query(request, {"page", "page_size", "sort", "email", "created_at_from", "created_at_to"})
    page = parse_page(query)
    order_by = parse_sort(query.get("sort"), SORT_COLUMNS, "-created_at")

    where = ["tenant_id = :tenant_id", "deleted_at IS NULL"]
    params: dict = {"tenant_id": session.tenant_id}
    if "email" in query:
        where.append("email = ANY(:emails)")
        params["emails"] = [e.strip().lower() for e in query["email"].split(",")]
    if "created_at_from" in query:
        where.append("created_at >= :created_at_from")
        params["created_at_from"] = parse_timestamp(query["created_at_from"], "created_at_from")
    if "created_at_to" in query:
        where.append("created_at < :created_at_to")
        params["created_at_to"] = parse_timestamp(query["created_at_to"], "created_at_to")

    condition = " AND ".join(where)
    total = conn.execute(text(f"SELECT count(*) FROM customers WHERE {condition}"), params).scalar_one()
    rows = conn.execute(
        text(f"SELECT * FROM customers WHERE {condition} ORDER BY {order_by}, id LIMIT :limit OFFSET :offset"),
        {**params, "limit": page.page_size, "offset": page.offset},
    ).mappings().all()
    return page_envelope([dump(customer_out(row)) for row in rows], total, page)


@router.post("/customers", status_code=201)
def create_customer(
    body: CustomerCreate,
    request: Request,
    response: Response,
    session: Session = Depends(current_session),
):
    customer_id = str(uuid.uuid4())
    with unit_of_work() as conn:
        row = conn.execute(
            text(
                """
                INSERT INTO customers (id, tenant_id, name, email, phone, tax_code, billing_address, internal_note,
                                       created_at, created_by, updated_at, updated_by, version)
                VALUES (:id, :tenant_id, :name, :email, :phone, :tax_code, CAST(:billing_address AS jsonb), NULL,
                        now(), :user_id, now(), :user_id, 1)
                ON CONFLICT DO NOTHING
                RETURNING *
                """
            ),
            {
                "id": customer_id,
                "tenant_id": body.tenant_id,
                "name": body.name,
                "email": body.email.strip().lower(),
                "phone": body.phone,
                "tax_code": body.tax_code,
                "billing_address": json.dumps(body.billing_address.model_dump()),
                "user_id": session.user_id,
            },
        ).mappings().first()
        if row is None:
            raise _email_taken()
        record_audit(conn, actor_from(request, session), "CUSTOMER_CREATED", "customer", customer_id, None, row)

    response.headers["Location"] = f"/customers/{customer_id}"
    response.headers["ETag"] = f'"{row["version"]}"'
    return {"data": customer_out(row).model_dump(mode="json", exclude_none=True)}


@router.get("/customers/{customer_id}")
def get_customer(
    customer_id: str,
    response: Response,
    session: Session = Depends(current_session),
    conn: Connection = Depends(get_conn),
):
    row = load_customer(conn, session.tenant_id, customer_id)
    if row is None:
        raise _not_found()
    response.headers["ETag"] = f'"{row["version"]}"'
    return {"data": dict(row)}


@router.put("/customers/{customer_id}")
def replace_customer(
    customer_id: str,
    body: CustomerReplace,
    response: Response,
    if_match: str | None = Header(default=None),
    session: Session = Depends(current_session),
):
    expected_version = parse_if_match(if_match)
    try:
        with unit_of_work() as conn:
            current = load_customer(conn, session.tenant_id, customer_id, for_update=True)
            if current is None:
                raise _not_found()
            if current["version"] != expected_version:
                raise _version_conflict()
            row = conn.execute(
                text(
                    """
                    UPDATE customers
                       SET name = :name, email = :email, phone = :phone, tax_code = :tax_code,
                           billing_address = CAST(:billing_address AS jsonb),
                           updated_at = now(), updated_by = :user_id, version = version + 1
                     WHERE id = :id
                     RETURNING *
                    """
                ),
                {
                    "id": current["id"],
                    "name": body.name,
                    "email": body.email.strip().lower(),
                    "phone": body.phone,
                    "tax_code": body.tax_code,
                    "billing_address": json.dumps(body.billing_address.model_dump()),
                    "user_id": session.user_id,
                },
            ).mappings().one()
    except IntegrityError:
        raise _email_taken() from None

    response.headers["ETag"] = f'"{row["version"]}"'
    return {"data": dump(customer_out(row))}


@router.delete("/customers/{customer_id}", status_code=204)
def delete_customer(
    customer_id: str,
    request: Request,
    if_match: str | None = Header(default=None),
    session: Session = Depends(current_session),
):
    expected_version = parse_if_match(if_match)
    with unit_of_work() as conn:
        current = load_customer(conn, session.tenant_id, customer_id, for_update=True)
        if current is None:
            raise _not_found()
        if current["version"] != expected_version:
            raise _version_conflict()
        deleted = conn.execute(
            text(
                """
                UPDATE customers
                   SET deleted_at = now(), updated_at = now(), updated_by = :user_id, version = version + 1
                 WHERE id = :id
                 RETURNING *
                """
            ),
            {"id": current["id"], "user_id": session.user_id},
        ).mappings().one()
        record_audit(conn, actor_from(request, session), "CUSTOMER_DELETED", "customer", current["id"], current, deleted)
    return Response(status_code=204)
