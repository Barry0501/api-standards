const express = require("express");
const db = require("../db");
const { requireSession } = require("../middleware/session");
const { asyncHandler } = require("../util");
const { allowQuery, pageEnvelope, parsePagination, parsePositiveInt } = require("../validation");
const { toAlertDto } = require("../dto");

const router = express.Router();

router.get(
  "/alerts",
  requireSession,
  asyncHandler(async (req, res) => {
    allowQuery(req.query, ["page", "page_size", "warehouse_id"]);
    const { page, pageSize } = parsePagination(req.query);

    const params = [req.session.tenantId];
    const where = ["tenant_id = $1", "deleted_at IS NULL"];
    if (req.query.warehouse_id !== undefined) {
      params.push(parsePositiveInt(req.query.warehouse_id, "warehouse_id"));
      where.push(`warehouse_id = $${params.length}`);
    }

    const { n } = await db.one(`SELECT count(*) AS n FROM alerts WHERE ${where.join(" AND ")}`, params);
    params.push(pageSize, (page - 1) * pageSize);
    const rows = await db.query(
      `SELECT * FROM alerts WHERE ${where.join(" AND ")} ORDER BY created_at DESC, id
        LIMIT $${params.length - 1} OFFSET $${params.length}`,
      params,
    );

    const unread = rows.filter((row) => row.acknowledged_at === null).map((row) => row.id);
    if (unread.length > 0) {
      await db.query(
        `UPDATE alerts
            SET acknowledged_at = now(), acknowledged_by = $1, updated_at = now(), updated_by = $1, version = version + 1
          WHERE id = ANY($2)`,
        [req.session.userId, unread],
      );
    }

    res.set("X-Total-Count", String(n));
    res.json(pageEnvelope(rows.map(toAlertDto), Number(n), { page, pageSize }));
  }),
);

module.exports = router;
