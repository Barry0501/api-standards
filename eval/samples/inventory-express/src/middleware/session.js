const config = require("../config");
const db = require("../db");
const { ApiError } = require("../errors");

async function loadSession(req, res, next) {
  req.session = null;
  const sessionId = req.cookies[config.sessionCookieName];
  if (!sessionId) return next();
  try {
    const row = await db.one(
      `SELECT s.id, s.user_id, s.tenant_id, u.role
         FROM sessions s JOIN users u ON u.id = s.user_id
        WHERE s.id = $1 AND s.revoked_at IS NULL AND s.expires_at > now() AND u.deleted_at IS NULL`,
      [sessionId],
    );
    if (row) req.session = { id: row.id, userId: row.user_id, tenantId: row.tenant_id, role: row.role };
    next();
  } catch (err) {
    next(err);
  }
}

function requireSession(req, res, next) {
  if (!req.session) return next(new ApiError(401, "UNAUTHENTICATED", "Sign in to continue."));
  next();
}

module.exports = { loadSession, requireSession };
