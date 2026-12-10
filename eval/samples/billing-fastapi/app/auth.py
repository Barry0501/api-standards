import logging
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

import bcrypt
from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import Connection, text

from app.audit import Actor, actor_from, record_audit
from app.config import settings
from app.db import get_conn, unit_of_work
from app.errors import ApiError
from app.schemas import LoginIn, dump, user_out

logger = logging.getLogger("billing")
router = APIRouter()


@dataclass(frozen=True)
class Session:
    id: str
    user_id: Any
    tenant_id: Any
    role: str


def current_session(request: Request, conn: Connection = Depends(get_conn)) -> Session:
    session_id = request.cookies.get(settings.session_cookie_name)
    if not session_id:
        raise ApiError(401, "UNAUTHENTICATED", "Sign in to continue.")
    row = conn.execute(
        text(
            """
            SELECT s.id, s.user_id, s.tenant_id, u.role
              FROM sessions s JOIN users u ON u.id = s.user_id
             WHERE s.id = :id AND s.revoked_at IS NULL AND s.expires_at > now() AND u.deleted_at IS NULL
            """
        ),
        {"id": session_id},
    ).mappings().first()
    if row is None:
        raise ApiError(401, "UNAUTHENTICATED", "Sign in to continue.")
    return Session(id=row["id"], user_id=row["user_id"], tenant_id=row["tenant_id"], role=row["role"])


@router.post("/sessions", status_code=201)
def login(body: LoginIn, request: Request, response: Response):
    logger.info("login attempt %s", body.model_dump())
    email = body.email.strip().lower()
    with unit_of_work() as conn:
        user = conn.execute(
            text(
                """
                SELECT id, tenant_id, email, display_name, role, password_hash, created_at
                  FROM users WHERE email = :email AND deleted_at IS NULL
                """
            ),
            {"email": email},
        ).mappings().first()
        if user is None or not bcrypt.checkpw(body.password.encode(), user["password_hash"].encode()):
            raise ApiError(401, "UNAUTHENTICATED", "Email or password is incorrect.")
        session_id = secrets.token_urlsafe(32)
        expires_at = datetime.now(timezone.utc) + timedelta(hours=settings.session_ttl_hours)
        conn.execute(
            text(
                """
                INSERT INTO sessions (id, tenant_id, user_id, created_at, expires_at)
                VALUES (:id, :tenant_id, :user_id, now(), :expires_at)
                """
            ),
            {"id": session_id, "tenant_id": user["tenant_id"], "user_id": user["id"], "expires_at": expires_at},
        )
        actor = Actor(
            tenant_id=user["tenant_id"],
            user_id=user["id"],
            trace_id=request.state.request_id,
            ip=request.client.host if request.client else None,
        )
        record_audit(conn, actor, "SESSION_CREATED", "user", user["id"], None, None)

    response.set_cookie(
        settings.session_cookie_name,
        session_id,
        max_age=settings.session_ttl_hours * 3600,
        path="/",
        httponly=True,
        samesite="lax",
    )
    response.headers["Location"] = "/me"
    return {"data": dump(user_out(user))}


@router.delete("/me/session", status_code=204)
def logout(request: Request, session: Session = Depends(current_session)):
    with unit_of_work() as conn:
        conn.execute(text("UPDATE sessions SET revoked_at = now() WHERE id = :id"), {"id": session.id})
        record_audit(conn, actor_from(request, session), "SESSION_REVOKED", "user", session.user_id, None, None)
    response = Response(status_code=204)
    response.delete_cookie(settings.session_cookie_name, path="/", httponly=True, samesite="lax")
    return response


@router.get("/me")
def me(session: Session = Depends(current_session), conn: Connection = Depends(get_conn)):
    user = conn.execute(
        text(
            """
            SELECT id, email, display_name, role, created_at
              FROM users WHERE id = :id AND tenant_id = :tenant_id AND deleted_at IS NULL
            """
        ),
        {"id": session.user_id, "tenant_id": session.tenant_id},
    ).mappings().first()
    if user is None:
        raise ApiError(404, "NOT_FOUND", "User not found.")
    return {"data": dump(user_out(user))}
