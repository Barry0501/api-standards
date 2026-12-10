function actorFrom(req) {
  return { tenantId: req.session.tenantId, actorId: req.session.userId, traceId: req.id, ip: req.ip };
}

function asJson(value) {
  return value === null || value === undefined ? null : JSON.stringify(value);
}

async function recordAudit(client, actor, entry) {
  await client.query(
    `INSERT INTO audit_log (tenant_id, actor_id, action, entity, entity_id, before, after, trace_id, ip, created_at)
     VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, now())`,
    [
      actor.tenantId,
      actor.actorId,
      entry.action,
      entry.entity,
      String(entry.entityId),
      asJson(entry.before),
      asJson(entry.after),
      actor.traceId,
      actor.ip,
    ],
  );
}

module.exports = { actorFrom, recordAudit };
