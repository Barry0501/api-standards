import json
from dataclasses import dataclass
from typing import Any

from fastapi import Request
from sqlalchemy import Connection, text


@dataclass(frozen=True)
class Actor:
    tenant_id: Any
    user_id: Any
    trace_id: str
    ip: str | None


def actor_from(request: Request, session) -> Actor:
    return Actor(
        tenant_id=session.tenant_id,
        user_id=session.user_id,
        trace_id=request.state.request_id,
        ip=request.client.host if request.client else None,
    )


def _json(value: Any) -> str | None:
    return None if value is None else json.dumps(dict(value), default=str)


def record_audit(conn: Connection, actor: Actor, action: str, entity: str, entity_id: Any, before: Any, after: Any) -> None:
    conn.execute(
        text(
            """
            INSERT INTO audit_log (tenant_id, actor_id, action, entity, entity_id, before, after, trace_id, ip, created_at)
            VALUES (:tenant_id, :actor_id, :action, :entity, :entity_id,
                    CAST(:before AS jsonb), CAST(:after AS jsonb), :trace_id, CAST(:ip AS inet), now())
            """
        ),
        {
            "tenant_id": actor.tenant_id,
            "actor_id": actor.user_id,
            "action": action,
            "entity": entity,
            "entity_id": str(entity_id),
            "before": _json(before),
            "after": _json(after),
            "trace_id": actor.trace_id,
            "ip": actor.ip,
        },
    )
