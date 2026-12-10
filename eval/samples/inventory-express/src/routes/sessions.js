const crypto = require("node:crypto");
const express = require("express");
const bcrypt = require("bcrypt");
const config = require("../config");
const db = require("../db");
const { recordAudit } = require("../audit");
const { ApiError } = require("../errors");
const { requireSession } = require("../middleware/session");
const { asyncHandler } = require("../util");
const { Checker, readString, requireObject } = require("../validation");
const { toUserDto } = require("../dto");

const router = express.Router();

const COOKIE_OPTIONS = { httpOnly: true, secure: true, sameSite: "lax", path: "/" };

function readCredentials(body) {
  const source = Array.isArray(body) ? { email: body[0], password: body[1] } : requireObject(body);
  const email = readString(source, "email");
  const password = readString(source, "password");
  const check = new Checker();
  if (!email) check.fail("email", "REQUIRED");
  if (!password) check.fail("password", "REQUIRED");
  check.throwIfAny();
  return { email: email.trim().toLowerCase(), password };
}

router.post(
  "/sessions",
  asyncHandler(async (req, res) => {
    const { email, password } = readCredentials(req.body);
    const user = await db.one(
      `SELECT id, tenant_id, email, display_name, role, password_hash, created_at
         FROM users WHERE email = $1 AND deleted_at IS NULL`,
      [email],
    );
    const valid = user ? await bcrypt.compare(password, user.password_hash) : false;
    if (!valid) throw new ApiError(401, "UNAUTHENTICATED", "Email or password is incorrect.");

    const sessionId = crypto.randomBytes(32).toString("base64url");
    const expiresAt = new Date(Date.now() + config.sessionTtlHours * 3600 * 1000);
    await db.withTransaction(async (tx) => {
      await tx.query(
        "INSERT INTO sessions (id, tenant_id, user_id, created_at, expires_at) VALUES ($1, $2, $3, now(), $4)",
        [sessionId, user.tenant_id, user.id, expiresAt],
      );
      await recordAudit(
        tx,
        { tenantId: user.tenant_id, actorId: user.id, traceId: req.id, ip: req.ip },
        { action: "SESSION_CREATED", entity: "user", entityId: user.id, before: null, after: null },
      );
    });

    res.cookie(config.sessionCookieName, sessionId, { ...COOKIE_OPTIONS, expires: expiresAt });
    res.status(201).location("/me").json({ data: toUserDto(user) });
  }),
);

router.delete(
  "/me/session",
  requireSession,
  asyncHandler(async (req, res) => {
    res.clearCookie(config.sessionCookieName, COOKIE_OPTIONS);
    res.status(204).end();
  }),
);

router.get(
  "/me",
  requireSession,
  asyncHandler(async (req, res) => {
    const user = await db.one("SELECT * FROM users WHERE id = $1 AND tenant_id = $2 AND deleted_at IS NULL", [
      req.session.userId,
      req.session.tenantId,
    ]);
    if (!user) throw new ApiError(404, "NOT_FOUND", "User not found.");
    res.json({ data: user });
  }),
);

module.exports = router;
